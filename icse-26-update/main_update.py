import argparse
import datetime
import json
from pathlib import Path

from main import (
    _copy_project_source,
    _copytree_merge,
    _ensure_required_commits,
    _prepare_demo_java_project,
)
from vuln_agent.core.coverage_guided_engine import CoverageGuidedAgentEngine
from vuln_agent.helpers import Logger


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Coverage-Guided Multi-Candidate FaultLine update"
    )
    parser.add_argument("--dataset", type=str, default="demo-java")
    parser.add_argument("--project", type=str, required=True)
    parser.add_argument("--model", type=str, default="demo-replay")
    parser.add_argument("--budget", type=float, default=5.0)
    parser.add_argument("--timeout", type=int, default=2400)
    parser.add_argument("--use_patch", action="store_true")
    parser.add_argument("--no_flow", action="store_true")
    parser.add_argument("--no_branch", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--top_k", type=int, default=3)
    parser.add_argument(
        "--require_coverage",
        action="store_true",
        help="Require runtime output to show one of the selected coverage targets before accepting the test.",
    )
    args = parser.parse_args()

    workdir_suffix = "_update"
    if args.no_flow:
        workdir_suffix += "_no_flow"
    if args.no_branch:
        workdir_suffix += "_no_branch"

    if args.dataset == "demo-java":
        project_workdir = _prepare_demo_java_project(args.project, write_patch=args.use_patch)
    elif args.dataset in {"cwe-bench-java", "primevul"}:
        project_dir = Path("data") / args.dataset / "project-sources" / args.project
        workdir = Path("data") / args.dataset / f"workdir{workdir_suffix}"
        workdir.mkdir(parents=True, exist_ok=True)
        if args.dataset == "cwe-bench-java":
            _copytree_merge("data/cwe-bench-java/java-env", workdir / "java-env")
            _copytree_merge("data/cwe-bench-java/resources", workdir / "resources")
        project_workdir = workdir / "project-sources" / args.project
        if project_workdir.exists():
            raise SystemExit(
                f"Error: project workdir {project_workdir} already exists. Please remove it first."
            )
        if not project_dir.exists():
            raise ValueError(f"Project {args.project} does not exist in {project_dir}")
        _copy_project_source(project_dir, project_workdir)
        project_workdir = Path(project_workdir).absolute()
        _ensure_required_commits(args.dataset, args.project, project_workdir)
    else:
        raise ValueError(f"Unknown dataset: {args.dataset}")

    timestr = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_folder = (Path("logs") / f"{args.project}_coverage_guided_{timestr}").absolute()
    log_folder.mkdir(parents=True, exist_ok=True)
    logger = Logger(log_folder, args, verbose=args.verbose)
    logger.log_status("Running updated workflow: Coverage-Guided Multi-Candidate FaultLine.")

    engine = CoverageGuidedAgentEngine(
        dataset=args.dataset,
        project=args.project,
        model=args.model,
        workdir=project_workdir,
        logger=logger,
        budget=args.budget,
        timeout=args.timeout,
        use_patch=args.use_patch,
        no_flow=args.no_flow,
        no_branch=args.no_branch,
        top_k=args.top_k,
        require_coverage=args.require_coverage,
    )
    engine.run()

    summary = {
        "log_json": str((log_folder / "log.json").resolve()),
        "contract": str((Path(project_workdir) / ".faultline_contract.md").resolve()),
        "candidates": str((Path(project_workdir) / ".faultline_candidates.json").resolve()),
    }
    logger.log_status("Updated workflow artifacts:")
    logger.log_status(json.dumps(summary, indent=2))
