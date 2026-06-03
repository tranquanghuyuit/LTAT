from vuln_agent.core.engine import AgentEngine
from vuln_agent.helpers import *
from vuln_agent.modules import (
    BranchReasoning,
    CoverageGuidedValidation,
    FlowReasoning,
    MultiCandidateDiscovery,
    TestGen,
)
from vuln_agent.conversation import Conversation
from vuln_agent.prompts import SYS_PROMPT


class CoverageGuidedAgentEngine(AgentEngine):
    def __init__(
        self,
        dataset,
        project,
        model,
        workdir,
        logger,
        budget=5.0,
        timeout=3600,
        use_patch=False,
        no_flow=False,
        no_branch=False,
        top_k=3,
        require_coverage=False,
    ):
        self.top_k = top_k
        self.require_coverage = require_coverage
        super().__init__(
            dataset=dataset,
            project=project,
            model=model,
            workdir=workdir,
            logger=logger,
            budget=budget,
            timeout=timeout,
            use_patch=use_patch,
            no_flow=no_flow,
            no_branch=no_branch,
        )

    def run(self):
        self.reset()
        discovery = MultiCandidateDiscovery(
            self.dataset,
            self.project,
            self.workdir,
            self.logger,
            top_k=self.top_k,
        ).run()
        candidate_context = discovery.get("contract_markdown", "")
        coverage_targets = self._coverage_targets(discovery)

        self.reset()
        conversation = Conversation(self.model, self.logger, temperature=0.3, budget=self.budget, timeout=self.timeout)
        conversation.add_message("system", SYS_PROMPT)

        if not self.no_flow:
            flow_reasoning = FlowReasoning(
                self.model,
                self.dataset,
                self.project,
                self.workdir,
                self.logger,
                init_conversation=conversation,
                use_patch=self.use_patch,
                max_turns=100,
                candidate_context=candidate_context,
            )
            flow = flow_reasoning.run()
            if not flow:
                self.logger.log_failure("Flow reasoning failed.")
                self.logger.log_result({"flow_reasoning": "failure"})
                return
            self.logger.log_result({"flow_reasoning": "success"})
        else:
            self.logger.log_status("Flow reasoning is disabled, using multi-candidate contract as test guidance.")
            flow = None

        if not self.no_branch:
            self.reset()
            conversation = Conversation(self.model, self.logger, temperature=0.3, budget=self.budget, timeout=self.timeout)
            conversation.add_message("system", SYS_PROMPT)

            branch_reasoning = BranchReasoning(
                self.model,
                self.dataset,
                self.project,
                self.workdir,
                self.logger,
                init_conversation=conversation,
                max_turns=100,
            )
            branches, conditions = branch_reasoning.run(flow)
            if not branches:
                self.logger.log_failure("Branch reasoning failed.")
                self.logger.log_result({"branch_reasoning": "failure"})
                return
            self.logger.log_result({"branch_reasoning": "success"})
        else:
            self.logger.log_status("Branch reasoning is disabled, using contract payload/oracle hints.")
            branches = None
            conditions = None

        self.reset()
        conversation = Conversation(self.model, self.logger, temperature=0.3, budget=self.budget, timeout=self.timeout)
        conversation.add_message("system", SYS_PROMPT)

        test_gen = TestGen(
            self.model,
            self.dataset,
            self.project,
            self.workdir,
            self.logger,
            init_conversation=conversation,
            flow=flow,
            conditions=conditions,
            max_turns=100,
            candidate_context=candidate_context,
        )
        status = test_gen.run()

        if status == "Failure":
            self.logger.log_failure("Test generation failed.")
            self.logger.log_result({"test_gen": "failure"})
            return
        self.logger.log_result({"test_gen": "success"})

        validation = CoverageGuidedValidation(
            self.dataset,
            self.project,
            self.workdir,
            self.logger,
            coverage_targets=coverage_targets,
            require_coverage=self.require_coverage,
        )

        for repair_attempt in range(5):
            start_time = time.time()
            start_time_str = f"{datetime.datetime.now()}"
            feedback = validation.validate()
            elapsed_time = time.time() - start_time
            self.logger.log_action({
                "type": "coverage_guided_validation",
                "start_time": start_time_str,
                "elapsed_time": elapsed_time,
                "repair_attempt": repair_attempt,
                "coverage_targets": coverage_targets,
            })
            if feedback["status"] == "Correct":
                self.logger.log_success("Coverage-guided validation passed.")
                self.logger.log_result({"validation": "success"})
                return
            if feedback["status"] == "Retry":
                self.logger.log_status("A deterministic repair was applied; retrying validation without an LLM repair call.")
                self.logger.log_result({"validation": "deterministic_repair"})
                continue
            if feedback["status"] == "Incorrect":
                self.logger.log_status("Giving typed coverage-guided feedback to test generation module...")
                self.logger.log_result({"validation": "incorrect"})
                repair_status = test_gen.repair(feedback["error"])
                if repair_status == "Failure":
                    self.logger.log_failure("LLM repair failed; stopping this run cleanly instead of crashing the web demo.")
                    self.logger.log_result({"validation": "repair_failure"})
                    break
                continue
            self.logger.log_failure("Validation failed due to an internal error.")
            self.logger.log_result({"validation": "failure"})
            break

        feedback = validation.validate()
        if feedback["status"] == "Correct":
            self.logger.log_success("Coverage-guided validation passed.")
            self.logger.log_result({"validation": "success"})
        elif feedback["status"] == "Retry":
            self.logger.log_status("A deterministic repair was applied during final validation; running one last validation pass.")
            feedback = validation.validate()
            if feedback["status"] == "Correct":
                self.logger.log_success("Coverage-guided validation passed.")
                self.logger.log_result({"validation": "success"})
            else:
                self.logger.log_status("Coverage-guided validation still needs repair after deterministic fix.")
                self.logger.log_result({"validation": "incorrect"})
        elif feedback["status"] == "Incorrect":
            self.logger.log_status("Coverage-guided validation incorrect.")
            self.logger.log_result({"validation": "incorrect"})
        else:
            self.logger.log_failure("Coverage-guided validation failed.")
            self.logger.log_result({"validation": "failure"})

    def _coverage_targets(self, discovery):
        candidates = discovery.get("candidates", [])
        if not candidates:
            return []
        return candidates[0].get("coverage_targets", [])
