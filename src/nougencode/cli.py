"""Command-line interface for NouGenCode."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="nougencode",
        description="NouGenCode: Universal Dynamic Deterministic Software Engineering Control Plane.",
    )
    subparsers = parser.add_subparsers(dest="subcommand", help="Optional subcommand")

    # discover subcommand (Waterflow)
    p_disc = subparsers.add_parser("discover", help="Discover local hardware, runtimes, and provider capabilities")
    p_disc.add_argument("--json", action="store_true", help="Output hardware and providers as JSON")

    # audit subcommand (Concentric Security Gate)
    p_audit = subparsers.add_parser("audit", help="Audit repository or file for security invariants, paths, and secrets")
    p_audit.add_argument("audit_target", nargs="?", default=".", help="Target file or directory to audit")

    # route subcommand (Empirical posterior preview)
    p_route = subparsers.add_parser("route", help="Empirically preview optimal provider resolution for a role")
    p_route.add_argument("--role", default="builder", help="Role to evaluate (architect, builder, critic, tester, security)")

    # git-state subcommand (tri-state working-tree check)
    p_gitstate = subparsers.add_parser("git-state", help="Tri-state working-tree check (clean/dirty/unknown) with staged/unstaged/untracked split")
    p_gitstate.add_argument("repo_path", nargs="?", default=".", help="Repository path (default: current directory)")
    p_gitstate.add_argument("--json", dest="git_json", action="store_true", help="Output as JSON")

    p_profile = subparsers.add_parser("capability-profile", help="Validate and resolve a scheduler capability profile")
    profile_subparsers = p_profile.add_subparsers(dest="profile_command", required=True)
    p_profile_validate = profile_subparsers.add_parser("validate", help="Validate profile evidence and print its current scheduler view")
    p_profile_validate.add_argument("profile_path", type=Path, help="Path to a JSON capability profile")
    p_profile_validate.add_argument("--as-of", help="Timezone-qualified ISO timestamp for deterministic freshness evaluation")

    p_golden = subparsers.add_parser("golden-slice", help="Assess a provenance-carrying evidence request and print a proof envelope")
    p_golden.add_argument("request_path", type=Path, help="Path to a golden-slice request JSON file")

    p_fabric = subparsers.add_parser("change-fabric", help="Validate change contract and execute trustworthy change fabric")
    p_fabric.add_argument("--session-id", default="session-cli", help="Session ID")
    p_fabric.add_argument("--contract-id", default="CC-CLI-001", help="Contract ID")
    p_fabric.add_argument("--files", nargs="*", default=[], help="Modified files")
    p_fabric.add_argument("--lines", type=int, default=0, help="Lines changed")
    p_fabric.add_argument("--json", action="store_true", help="Output summary as JSON")

    p_sweep = subparsers.add_parser(
        "sweep",
        help="NouGen Context Mode gate + non-destructive dirty-repo hygiene + skills recursion",
    )
    p_sweep.add_argument("roots", nargs="*", type=Path, help="Roots to scan for git repos and SKILL.md (default: cwd)")
    p_sweep.add_argument("--apply", action="store_true", help="Preserve dirty work as local hygiene/snapshot-* branches (HEAD/index/worktree untouched)")
    p_sweep.add_argument("--push", action="store_true", help="With --apply: push snapshot branches of verified-PRIVATE repos only")
    p_sweep.add_argument("--json", action="store_true", help="Output the full report as JSON")
    p_sweep.add_argument("--no-persist", action="store_true", help="Do not write the summary back to shards")

    p_clean = subparsers.add_parser(
        "cleanup",
        help="Report-only cleanup pass: rank files by repair priority, redundancy and trust-boundary risk",
    )
    p_clean.add_argument("root", nargs="?", default=".", type=Path, help="Repository root (default: cwd)")
    p_clean.add_argument("--top", type=int, default=15, help="Rows per ranking and proposals shown (default: 15)")
    p_clean.add_argument("--weights", help="JSON file overriding cleanup weights/thresholds")
    p_clean.add_argument("--include-tests", action="store_true", help="Score test files too")
    p_clean.add_argument("--json", action="store_true", help="Output the full report as JSON")

    p_elev = subparsers.add_parser(
        "elevate",
        help="Execute 24/7 autonomous hardening & elevation cadence (tests, invariants, dead code, cleanup, UDCT, shards)",
    )
    p_elev.add_argument("root", nargs="?", default=".", type=Path, help="Target repository root (default: cwd)")
    p_elev.add_argument("--json", action="store_true", help="Output elevation report as JSON")
    p_elev.add_argument("--apply", action="store_true", help="Apply auto-repairs to path leaks and unused imports")
    p_elev.add_argument("--no-persist", action="store_true", help="Skip persisting elevation telemetry to NouGen Shards")

    p_bench = subparsers.add_parser(
        "bench",
        help="Execute deterministic verification benchmarks (UDCT polyglot, AST precision, surgical edit)",
    )
    p_bench.add_argument("--suite", choices=["udct", "ast", "edit", "all"], default="all", help="Benchmark suite to run (default: all)")
    p_bench.add_argument("--json", action="store_true", help="Output benchmark scoreboard as JSON")
    p_bench.add_argument("--no-persist", action="store_true", help="Skip persisting benchmark scoreboard to NouGen Shards")

    # scan subcommand: the default scan with an explicit path. A bare path as
    # the first argument is taken for a subcommand name by argparse, so
    # `nougencode <path>` only works for the default "."; `nougencode scan <path>`
    # works for any path.
    p_scan = subparsers.add_parser("scan", help="AST dead code, orphan and dependency scan of a path (the default command)")
    p_scan.add_argument("scan_path", nargs="?", default=".", help="Target directory or file to scan (default: current directory)")
    p_scan.add_argument("--save-shard", action="store_true", help="Record scan receipt into NouGen shards")
    p_scan.add_argument("--no-ast", action="store_true", help="Skip AST deadcode scanner")
    p_scan.add_argument("--no-orphans", action="store_true", help="Skip orphan root script scanner")
    p_scan.add_argument("--no-deps", action="store_true", help="Skip dependency scanner")
    p_scan.add_argument("--json", action="store_true", help="Output summary as JSON")

    p_books = subparsers.add_parser("books-plan", help="Create a candidate Books launch plan (offline, no capture or publishing)")
    p_books.add_argument("spec", type=Path, help="Path to chapter, companion and visual plan JSON")

    # Default scan flags
    parser.add_argument("path", nargs="?", default=".", help="Target directory or file to scan (default: current directory)")
    parser.add_argument("-i", "--interactive", action="store_true", help="Launch interactive autonomous terminal session")
    parser.add_argument("--save-shard", action="store_true", help="Record scan receipt into NouGen shards")
    parser.add_argument("--no-ast", action="store_true", help="Skip AST deadcode scanner")
    parser.add_argument("--no-orphans", action="store_true", help="Skip orphan root script scanner")
    parser.add_argument("--no-deps", action="store_true", help="Skip dependency scanner")
    parser.add_argument("--json", action="store_true", help="Output summary as JSON")

    args = parser.parse_args()

    # Handle Subcommands
    if args.subcommand == "books-plan":
        from .ytbooks.plan import build_plan
        try:
            plan = build_plan(json.loads(args.spec.read_text(encoding="utf-8")))
            print(json.dumps(plan, indent=2, allow_nan=False))
        except (OSError, ValueError, KeyError, TypeError):
            print("Invalid Books planning specification", file=sys.stderr)
            return 1
        return 0

    if args.subcommand == "cleanup":
        from .cleanup import load_weights, run_cleanup_pass
        report = run_cleanup_pass(args.root, weights=load_weights(args.weights),
                                  include_tests=args.include_tests, top=args.top)
        if args.json:
            print(json.dumps(report, indent=2, default=str))
            return 0
        print(f"cleanup pass: {report['files_scored']} files, actions {report['actions']}, "
              f"J(if all accepted)={report['J_if_all_accepted']}, mutations={report['mutations']}")
        for key in ("RP", "RED", "TBR"):
            print(f"  top by {key}: " + ", ".join(report["rank_by"][key][:5]))
        for p in report["proposed"]:
            review = " [review]" if p["requires_review"] else ""
            print(f"  {p['action']:<12} {p['action_value']:.3f}  SG={p['expected_SG']:+.2f}  "
                  f"dID={p['delta_ID']:+.4f}  {p['file']}{review}")
            print(f"      tests: {'; '.join(p['test_obligations'][:3])}")
        print(report["note"])
        return 0

    if args.subcommand == "elevate":
        from .elevate import ElevationEngine
        engine = ElevationEngine(args.root)
        report = engine.run_elevation(apply_repairs=args.apply, persist=not args.no_persist)
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(report.to_markdown())
        return 0 if report.is_healthy else 1

    if args.subcommand == "bench":
        from .bench import BenchmarkEngine, BenchmarkSuite
        engine = BenchmarkEngine()
        suite_enum = BenchmarkSuite(args.suite)
        report = engine.run_benchmarks(suite=suite_enum, persist=not args.no_persist)
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(report.to_markdown())
        return 0 if report.failed_benchmarks == 0 else 1

    if args.subcommand == "sweep":
        from . import sweep as sw
        if args.push and not args.apply:
            parser.error("--push requires --apply")
        report = sw.sweep(args.roots or [Path.cwd()], apply=args.apply, push=args.push)
        persisted = False if args.no_persist else sw.persist(report)
        if args.json:
            print(json.dumps(report.to_dict() | {"persisted": persisted}, indent=2, default=str))
        else:
            print(report.summary())
            for r in report.repos:
                if r.dirty:
                    extra = f" -> {r.snapshot}{' (pushed)' if r.pushed else ''}" if r.snapshot else ""
                    print(f"  {r.path} [{r.branch}, {r.visibility}] {r.counts()}{extra}{('  ' + r.note) if r.note else ''}")
            for i in report.skill_issues[:30]:
                print(f"  skill {i.skill}: {i.problem}")
            print(f"persisted to shards: {persisted}")
        return 0

    if args.subcommand == "discover":
        from .discovery.waterflow import WaterflowDiscovery
        hw = WaterflowDiscovery.inspect_hardware()
        providers = WaterflowDiscovery.discover_providers()
        if args.json:
            print(json.dumps({
                "hardware": hw.__dict__,
                "providers": {k: v.__dict__ for k, v in providers.items()},
            }, indent=2))
        else:
            print(f"Hardware: {hw.os_name} ({hw.architecture}) | {hw.cpu_cores} cores | GPU: {hw.has_gpu} ({hw.gpu_type})")
            print("Discovered Providers:")
            for pid, cap in providers.items():
                avail = "ONLINE" if cap.is_available else "OFFLINE"
                print(f"  * {cap.name} [{avail}] — Roles: {', '.join(cap.supported_roles)} ({cap.cost_tier})")
        return 0

    if args.subcommand == "git-state":
        from .repo.git_state import EXIT_CODES, inspect, render
        gs = inspect(args.repo_path)
        print(json.dumps(gs.to_dict(), indent=2) if (args.git_json or args.json) else render(gs))
        return EXIT_CODES[gs.state]

    if args.subcommand == "audit":
        from .security.invariants import ConcentricSecurityGate
        audit_path = Path(args.audit_target).resolve()
        violations = []
        if audit_path.is_file():
            violations.extend(ConcentricSecurityGate.audit_code(audit_path.read_text(errors="replace")))
        elif audit_path.is_dir():
            for f in audit_path.rglob("*.py"):
                if any(p in f.parts for p in (".venv", "node_modules", ".git")):
                    continue
                violations.extend(ConcentricSecurityGate.audit_code(f.read_text(errors="replace")))
        if violations:
            print(f"⚠️ Found {len(violations)} security / invariant violations:")
            for v in violations:
                print(f"  - [{v.violation_type}] {v.message} ({v.matched_snippet})")
            return 1
        print("✅ Invariant audit passed: 0 secrets, 0 personal paths, 0 security leaks.")
        return 0

    if args.subcommand == "route":
        from .roles.contracts import EngineeringRole
        from .router.empirical_router import EmpiricalProviderRouter, TaskSpecification
        from .discovery.waterflow import WaterflowDiscovery
        providers = WaterflowDiscovery.discover_providers()
        router = EmpiricalProviderRouter()
        role_enum = EngineeringRole.BUILDER
        try:
            role_enum = EngineeringRole(args.role.upper())
        except ValueError:
            pass
        task = TaskSpecification(role=role_enum)
        chosen, score = router.resolve_provider(task, providers)
        print(f"Empirical Posterior Routing for Role [{role_enum.value.upper()}]:")
        if chosen:
            print(f"  Optimal Provider: {chosen.name} (Utility: {score:.3f})")
        else:
            print("  No currently active provider declared for this role.")
        return 0

    if args.subcommand == "capability-profile":
        from .capability_profile import CapabilityProfileError, capability_summary, load_profile

        try:
            profile = load_profile(args.profile_path)
            as_of = datetime.fromisoformat(args.as_of.replace("Z", "+00:00")) if args.as_of else None
            print(json.dumps(capability_summary(profile, as_of=as_of), sort_keys=True))
        except (CapabilityProfileError, ValueError) as exc:
            sys.stderr.write(f"Capability profile invalid: {exc}\n")
            return 2
        return 0

    if args.subcommand == "golden-slice":
        from .core.golden_slice import run_golden_slice_request

        try:
            request = json.loads(args.request_path.read_text(encoding="utf-8"))
            result = run_golden_slice_request(request)
            print(json.dumps(result.to_dict(), sort_keys=True))
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            sys.stderr.write(f"Golden-slice request invalid: {exc}\n")
            return 2
        return 0

    if args.subcommand == "change-fabric":
        from .fabric import ChangeContract, FunctionalRequirement, ReviewConstraint, ChangeFabricEngine

        contract = ChangeContract(
            contract_id=args.contract_id,
            title="CLI Change Fabric Invocation",
            functional_requirements=(
                FunctionalRequirement(
                    req_id="FR-CLI",
                    description="Autonomous change execution",
                    target_artifacts=tuple(args.files) if args.files else ("src/nougencode/cli.py",),
                    invariants=("DETERMINISTIC_PROOF",),
                    acceptance_tests=(),
                ),
            ),
            review_constraints=ReviewConstraint(
                constraint_id="RC-CLI",
                max_mutation_files=20,
                max_mutation_lines=2000,
                required_reviewers=("Apollo",),
                forbidden_patterns=(),
            ),
        )

        engine = ChangeFabricEngine()
        result = engine.execute_change_cycle(
            session_id=args.session_id,
            contract=contract,
            modified_files=args.files,
            lines_changed=args.lines,
        )

        if args.json:
            print(json.dumps({
                "status": result.status,
                "session_id": result.session_id,
                "contract_id": result.contract_id,
                "receipt_hash": result.receipt_hash,
                "coherence_debt": result.coherence_report.coherence_debt_score,
                "route": {
                    "provider": result.route_decision.selected_provider_id,
                    "model": result.route_decision.selected_model_id,
                },
                "mutation_valid": result.mutation_valid,
            }, indent=2))
        else:
            print(f"Change Fabric Execution: [{result.status}]")
            print(f"  Receipt Hash: {result.receipt_hash}")
            print(f"  Coherence Debt: {result.coherence_report.coherence_debt_score}")
            print(f"  Route: {result.route_decision.selected_provider_id} -> {result.route_decision.selected_model_id}")
            print(f"  Mutation Valid: {result.mutation_valid}")
        return 0 if result.status == "ACCEPTED" else 1

    if args.subcommand == "scan":
        args.path = args.scan_path
    target_path = Path(args.path).resolve()

    if not target_path.exists():
        sys.stderr.write(f"Error: Path '{target_path}' does not exist.\n")
        return 1

    if args.interactive:
        from .repl import ReplSession
        repl = ReplSession(target_path if target_path.is_dir() else target_path.parent)
        repl.start()
        return 0

    from .models import ScanSummary
    summary = ScanSummary(
        target_root=str(target_path),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )

    # 1. AST Scanner
    if not args.no_ast:
        from .scanners.ast_scanner import AstDeadCodeScanner
        ast_scanner = AstDeadCodeScanner()
        if target_path.is_file() and target_path.suffix == ".py":
            summary.files_scanned += 1
            for issue in ast_scanner.scan_file(target_path):
                summary.add_issue(issue)
        elif target_path.is_dir():
            for py_file in target_path.rglob("*.py"):
                if any(p in py_file.parts for p in (".venv", "node_modules", ".git", "__pycache__")):
                    continue
                summary.files_scanned += 1
                for issue in ast_scanner.scan_file(py_file):
                    summary.add_issue(issue)

    # 2. Orphan Scanner
    if not args.no_orphans and target_path.is_dir():
        from .scanners.orphan_scanner import OrphanFileScanner
        orphan_scanner = OrphanFileScanner(target_path)
        for issue in orphan_scanner.scan_orphans():
            summary.add_issue(issue)

    # 3. Dependency Scanner
    if not args.no_deps and target_path.is_dir():
        from .scanners.dep_scanner import DependencyScanner
        dep_scanner = DependencyScanner(target_path)
        for issue in dep_scanner.scan_dependencies():
            summary.add_issue(issue)

    shard_id = None
    if args.save_shard:
        from .shard_recorder import ShardRecorder
        recorder = ShardRecorder()
        shard_id = recorder.record_scan_receipt(summary)

    if args.json:
        out = summary.to_dict()
        if shard_id:
            out["shard_id"] = shard_id
        print(json.dumps(out, indent=2))
    else:
        from .reporters.console import ConsoleReporter
        reporter = ConsoleReporter()
        reporter.print_summary(summary, shard_id)

    return 0


if __name__ == "__main__":
    sys.exit(main())
