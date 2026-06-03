from vuln_agent.core.engine import AgentEngine
from vuln_agent.helpers import *
import stat


def _git_result(cwd, *args):
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _git(cwd, *args):
    result = _git_result(cwd, *args)
    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode,
            ["git", *args],
            output=result.stdout,
            stderr=result.stderr,
        )


def _remove_tree(path):
    def _make_writable_and_retry(func, target, exc_info):
        os.chmod(target, stat.S_IWRITE)
        func(target)

    shutil.rmtree(path, onerror=_make_writable_and_retry)


def _copytree_merge(src, dst):
    src = Path(src)
    dst = Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        target = dst / item.name
        if target.exists():
            continue
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)


def _copy_project_source(src, dst):
    src = Path(src)
    dst = Path(dst)
    if os.name == "nt":
        dst.parent.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            [
                "robocopy",
                str(src),
                str(dst),
                "/E",
                "/NFL",
                "/NDL",
                "/NJH",
                "/NJS",
                "/NP",
                "/R:1",
                "/W:1",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode >= 8:
            raise RuntimeError(
                f"robocopy failed with exit code {result.returncode}\n"
                f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
            )
        return
    shutil.copytree(src, dst)


def _commit_exists(cwd, commit):
    if not commit:
        return True
    return _git_result(cwd, "cat-file", "-e", f"{commit}^{{commit}}").returncode == 0


def _fetch_commit(cwd, commit):
    if not commit or _commit_exists(cwd, commit):
        return
    attempts = [
        ("fetch", "--depth", "1", "origin", commit),
        ("fetch", "origin", commit),
        ("fetch", "--unshallow", "origin"),
        ("fetch", "--tags", "origin"),
    ]
    for attempt in attempts:
        result = _git_result(cwd, *attempt)
        if result.returncode == 0 and _commit_exists(cwd, commit):
            return
    print(f"Warning: could not fetch commit {commit} in {cwd}.")


def _load_commit_info(dataset, project):
    if dataset == "cwe-bench-java":
        commit_path = Path("data") / "cwe-bench-java" / "data" / "processed" / project / ".commit_info.json"
        if commit_path.exists():
            return json.loads(commit_path.read_text(encoding="utf-8"))
    if dataset == "primevul":
        info_path = Path("data") / "primevul" / "processed_info.json"
        if info_path.exists():
            info = json.loads(info_path.read_text(encoding="utf-8"))
            project_info = info.get(project, {})
            return {
                "vulnerable_commit": project_info.get("parent_commit"),
                "fix_commit": project_info.get("fix_commit"),
            }
    return {}


def _ensure_required_commits(dataset, project, project_workdir):
    commit_info = _load_commit_info(dataset, project)
    _fetch_commit(project_workdir, commit_info.get("vulnerable_commit"))
    _fetch_commit(project_workdir, commit_info.get("fix_commit"))


def _prepare_demo_java_project(project, write_patch=False):
    repo_root = Path.cwd()
    template_dir = repo_root / "data" / "demo-java" / "projects" / project
    fix_file = repo_root / "data" / "demo-java" / "fixes" / project / "FileServer.java"
    if not template_dir.exists():
        raise ValueError(f"Demo project {project} does not exist in {template_dir}")
    if not fix_file.exists():
        raise ValueError(f"Demo fixed source {fix_file} does not exist")

    workdir = repo_root / "data" / "demo-java" / "workdir"
    workdir.mkdir(parents=True, exist_ok=True)
    project_workdir = workdir / "project-sources" / project
    if project_workdir.exists():
        expected_root = (workdir / "project-sources").resolve()
        resolved = project_workdir.resolve()
        if expected_root not in resolved.parents:
            raise RuntimeError(f"Refusing to remove unexpected path {resolved}")
        _remove_tree(project_workdir)
    shutil.copytree(template_dir, project_workdir)

    _git(project_workdir, "init")
    _git(project_workdir, "config", "user.email", "faultline-demo@example.local")
    _git(project_workdir, "config", "user.name", "FaultLine Demo")
    _git(project_workdir, "add", ".")
    _git(project_workdir, "commit", "-m", "vulnerable demo version")
    vulnerable_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project_workdir, text=True).strip()

    target_file = project_workdir / "src" / "main" / "java" / "com" / "example" / "demo" / "FileServer.java"
    shutil.copy(fix_file, target_file)
    _git(project_workdir, "add", ".")
    _git(project_workdir, "commit", "-m", "fix path traversal")
    fix_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project_workdir, text=True).strip()
    if write_patch:
        fix_patch = subprocess.check_output(["git", "diff", vulnerable_commit, fix_commit], cwd=project_workdir, text=True)
        (project_workdir / ".fix.patch").write_text(fix_patch, encoding="utf-8")

    _git(project_workdir, "checkout", vulnerable_commit)
    shutil.copy(project_workdir / "Dockerfile.vuln", project_workdir / ".Dockerfile.backup")
    (project_workdir / ".build_diff.patch").write_text("\n", encoding="utf-8")
    (project_workdir / ".commit_info.json").write_text(json.dumps({
        "vulnerable_commit": vulnerable_commit,
        "fix_commit": fix_commit,
    }, indent=2), encoding="utf-8")
    return project_workdir.absolute()

if __name__ == '__main__':

    parser = argparse.ArgumentParser(description='Vuln Agent - generating vulnerability test cases')
    parser.add_argument('--dataset',    type=str,     default='cwe-bench-java', help='Dataset to use')
    parser.add_argument('--project',    type=str,     required=True,            help='Project to use')
    parser.add_argument('--model',      type=str,     default='claude37',       help='Model to use')
    parser.add_argument('--budget',     type=float,   default=5.0,              help='Budget in dollars')
    parser.add_argument('--timeout',    type=int,     default=2400,             help='Time budget in seconds')
    parser.add_argument('--use_patch',  action='store_true',                    help='Use patch file if available')
    parser.add_argument('--no_flow',   action='store_true',                    help='Disable flow analysis')
    parser.add_argument('--no_branch', action='store_true',                    help='Disable branch analysis')
    parser.add_argument('--verbose',    action='store_true',                    help='Enable verbose output')
    args = parser.parse_args()

    workdir_suffix = "_no_flow" if args.no_flow else ""
    workdir_suffix += "_no_branch" if args.no_branch else ""

    if args.dataset == 'demo-java':
        project_workdir = _prepare_demo_java_project(args.project, write_patch=args.use_patch)
    elif args.dataset == 'cwe-bench-java' or args.dataset == 'primevul':
        project_dir = Path('data') / args.dataset / 'project-sources' / args.project
        workdir = Path('data') / args.dataset / f'workdir{workdir_suffix}'
        if not workdir.exists():
            workdir.mkdir(parents=True, exist_ok=True)
        if args.dataset == 'cwe-bench-java':
            java_env_dir = workdir / 'java-env'
            _copytree_merge('data/cwe-bench-java/java-env', java_env_dir)
            resources_dir = workdir / 'resources'
            _copytree_merge('data/cwe-bench-java/resources', resources_dir)
        project_workdir = workdir / 'project-sources' / args.project
        if project_workdir.exists():
            print(f"Error: project workdir {project_workdir} already exists. Please remove it first.")
            exit(1)
        if not project_dir.exists():
            raise ValueError(f"Project {args.project} does not exist in {project_dir}")
        _copy_project_source(project_dir, project_workdir)
        project_workdir = Path(project_workdir).absolute()
        if not project_workdir.exists():
            raise ValueError(f"{project_workdir} does not exist after copying from {project_dir}")
        _ensure_required_commits(args.dataset, args.project, project_workdir)
    else:
        raise ValueError(f"Unknown dataset: {args.dataset}")
    
    timestr = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    log_folder = Path("logs") / f"{args.project}_{timestr}"
    if not log_folder.exists():
        log_folder.mkdir(parents=True, exist_ok=True)

    logger = Logger(log_folder.absolute(), args, verbose=args.verbose)

    engine = AgentEngine(dataset=args.dataset,
                        project=args.project,
                        model=args.model,
                        workdir=project_workdir,
                        logger=logger,
                        budget=args.budget,
                        timeout=args.timeout,
                        use_patch=args.use_patch,
                        no_flow=args.no_flow,
                        no_branch=args.no_branch)

    engine.run()
 
    engine.print_results()
