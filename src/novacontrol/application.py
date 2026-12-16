"""NovaControl application composition root."""

from __future__ import annotations

import asyncio
import copy
import logging
import os
import re
import shlex
import shutil
import socket
import sys
import tempfile
import time
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from collections.abc import Awaitable, Callable, Coroutine, Mapping, Sequence
from contextvars import ContextVar
from typing import Any, TypeAlias, cast
from uuid import uuid4

from novacontrol.agents import (
    STAGE_ORDER,
    AgentModule,
    AgentRegistry,
    AgentRole,
    AgentTask,
    CollaborationEngine,
    CollaborationPlan,
    CollaborationPolicy,
    CoordinatorAgent,
    DataAnalysisAgent,
    DeveloperAgent,
    ResearchAgent,
    RunnableAgent,
    SpecialistPipeline,
    SpecializedAgent,
    VerificationAgent,
    build_default_agents,
)
from novacontrol.agents.developer import recognise_test_command
from novacontrol.application_helpers import (
    ApprovedApprovalGateway,
    build_auto_code_changes,
    build_preview_payload,
    parse_browser_command,
    parse_phone_command,
    resolve_phone_target,
    verify_code_changes,
)
from novacontrol.agentcore import (
    ActionEngine,
    AdaptivePlanner,
    AgenticOrchestrator,
    ApplicationKnowledgeGraph,
    EvaluationLedger,
    RecoveryEngine,
    TaskInterpreter,
    UiPerceptionEngine,
    Verifier,
)
from novacontrol.audit import (
    AUDIT_DIRECTORY,
    AUDIT_FILENAME,
    AuditLogger,
    AuditRecord,
    JsonlAuditSink,
    Redactor,
    RetentionPolicy,
)
from novacontrol.automation import (
    AUTOMATION_RUN_SCOPE,
    AutomationCondition,
    AutomationEngine,
    AutomationManager,
    AutomationOutcome,
    AutomationRun,
    AutomationRunStatus,
    AutomationStatus,
    AutomationTask,
    ConditionKind,
    Schedule,
    parse_schedule,
    strip_schedule,
)
from novacontrol.brain import BrainDecision, BrainIntent, BrainRequest, NovaBrain
from novacontrol.brain.brain import looks_like_research_question
from novacontrol.brain.scratch import scratchable_intent
from novacontrol.browser import BrowserAutomationController, BrowserAutomationModule, PlaywrightBrowserRunner
from novacontrol.computer import ComputerOperationHistory, ComputerOperator, DeviceRegistry, probe_displays
from novacontrol.core.activity import RecentActivityLog
from novacontrol.core.buglog import BugLog
from novacontrol.core.chat_transcript import ChatTranscriptStore
from novacontrol.core.config import NovaControlConfig
from novacontrol.core.events import Event, EventBus, EventType, task_event_name
from novacontrol.core.runtime import EventDrivenRuntime
from novacontrol.core.security import (
    DenyByDefaultApprovalGateway,
    PermissionScope,
    RiskLevel as OperationalRiskLevel,
)
from novacontrol.desktop import DesktopAutomationController, DesktopAutomationModule, LocalDesktopRunner
from novacontrol.desktop.capture import capture_supported_here
from novacontrol.desktop.vision import VisionController
from novacontrol.evaluation import (
    AgentTrajectory,
    DataQualityFilter,
    EvaluationConfig,
    EvaluationEngine,
    EvaluationModule,
    EvaluationService,
    MetricsCalculator,
    QualityConfig,
    RewardConfig,
    RewardEngine,
    TrajectoryRecorder,
    build_repositories,
)
from novacontrol.explore import ExploreModule, ExploreRequest, ExploreService, set_explore_cache_provider
from novacontrol.preference import (
    ALGORITHMS,
    PreferenceManager,
    PreferenceModule,
    PreferenceQualityConfig,
    PreferenceRules,
    PreferenceTrainingConfig,
    build_preference_repositories,
)
from novacontrol.rlhf import (
    MODES,
    RLHFManager,
    RLHFModule,
    RLTrainingConfig,
    RewardDatasetRules,
    build_rlhf_repositories,
)
from novacontrol.rlvr import (
    CritiqueConfig,
    RLVRManager,
    RLVRModule,
    RLVREvaluator,
    RLVRTrainingConfig,
    VerifiableRewardConfig,
    VerifierPolicyConfig,
    build_rlvr_repositories,
)
# Aliased on purpose. ``Verifier`` above is the agentcore action verifier (Phase
# 12); an RLVR verifier is a different object that answers a checkable question
# about an observation, and importing it under its own name would shadow it.
from novacontrol.rlvr.verifiers import Verifier as RLVRVerifier
from novacontrol.training import (
    ResourceEstimator,
    SFTModelRegistry,
    SelectionRules,
    SplitConfig,
    TrainingConfig,
    TrainingManager,
    TrainingModule,
    build_training_repositories,
)
from novacontrol.decision import (
    Decision,
    DecisionEngine,
    DecisionEnvironment,
    DecisionRoute,
    DecisionType,
    INTENT_HANDLERS,
    SEQUENCING_HANDLERS,
    build_decision_provider,
)
from novacontrol.intelligence import GlobalInputIntelligence, UnderstandResult
from novacontrol.intelligence.model_manager import OllamaBackend
from novacontrol.intelligence.intent import (
    CapabilityAvailability,
    CapabilityRegistry,
    IntentName,
    RiskLevel,
    StructuredIntent,
    resolve_intent,
)
from novacontrol.intelligence.telemetry import request_id_for
from novacontrol.integrations import (
    CLOUD_LLM_PRESETS,
    build_cloud_provider,
    build_llm_provider_from_environment,
    build_ollama_provider,
    build_vision_provider,
    cloud_llm_presets,
    get_cloud_preset,
    make_ollama_reprobe,
    ollama_models,
    validate_cloud_key,
)
from novacontrol.integrations.llm import (
    _redact_key,
    ollama_disabled,
    provider_supports_vision,
)
from novacontrol.knowledge import (
    KnowledgeBase,
    KnowledgeManager,
    KnowledgeModule,
    ProjectDetector,
    knowledge_tools,
)
from novacontrol.memory import (
    KnowledgeAccess,
    KnowledgeCategory,
    KnowledgeContext,
    KnowledgeKind,
    KnowledgePrivacy,
    KnowledgeRetention,
    KnowledgeSource,
    MemoryManager,
    MemoryModule,
    MemoryNamespace,
    PersonalKnowledgeService,
    SqliteMemoryStore,
    remember_explicit_text,
)
from novacontrol.memory.routing import unavailable_context
from novacontrol.models import (
    KeepAliveSettings,
    ModelCapability,
    ModelLoadOutcome,
    ModelManager,
    ModelProbeSnapshot,
    ModelProfile,
    ModelRegistry,
)
from novacontrol.models.adaptive import (
    AdaptiveModelRouter,
    ModelEndpoint,
    ProviderKind,
    ProviderRecord,
    RoutingPreferences,
)
from novacontrol.novaforge.actions import ScreenInput
from novacontrol.novaforge.launcher import (
    ALREADY_RUNNING,
    AMBIGUOUS_MATCH,
    INSTALLED_AND_LAUNCHABLE,
    NOT_FOUND_ON_INTERNAL_STORAGE,
    GameCatalog,
    GameLaunchService,
    candidate_title,
    game_request,
    row_matches,
)
from novacontrol.novaforge import (
    ClosedLoopRunner,
    DecisionSeer,
    FixedKeyPolicy,
    HarnessReadyPolicy,
    HarnessStagesPolicy,
    LoopLimits,
    LoopResult,
    MissionValidationError,
    ModelDecisionPolicy,
    NovaForgeBenchmarkLab,
    NovaForgeCoach,
    NovaForgeEvaluationLab,
    NovaForgeExperimentLab,
    NovaForgeManager,
    ObservationBuilder,
    PolicyTrial,
    ScreenTextReader,
    SessionConflictError,
    VisionDescriber,
    summaries_by_policy,
    summarise,
    trial_rows,
    vision_timeout_from_environment,
)
from novacontrol.operations import (
    DEFAULT_TASK_SCOPE,
    AutonomyLevel,
    NotificationKind,
    ObjectiveKind,
    OperationTask,
    OperationsService,
    TaskKind,
    TaskOutcome,
)
from novacontrol.persistence import JsonStateStore
from novacontrol.continual import (
    ContinualLearningEngine,
    InMemoryContinualLearningStore,
    JsonContinualLearningStore,
    StepEvidence,
)
from novacontrol.continual.benchmark import LearningBenchmark
from novacontrol.phone import PhoneControlController, PhoneControlModule
from novacontrol.planning import (
    AgentLoop,
    Plan,
    PlanCompiler,
    PlanStep,
    PlanningEngine,
    PlanningModule,
    RetryPolicy,
    StepContext,
    VerificationSpec,
    WorkflowExecutor,
    WorkflowResult,
)
from novacontrol.planning.engine import steps_id
# ── Phase 24: planning, reasoning and action policy ─────────────────────
# Imported here rather than beside the Phase 4 planner because it CONSUMES the
# layers that come later in this file's build order: a grounded fact is read
# from Phase 22's world model, an outcome estimate may cite a Phase 23 learned
# rule, and authorization is the SAME permission layer the tool executor gates
# on. The planner itself is the Phase 4 plan vocabulary — this phase adds the
# goal, the candidate comparison and the pre-step revalidation, not a second
# executor and not a second approval check.
from novacontrol.planning.capabilities import (
    capability_rows as planning_capability_rows,
    register_planning_capabilities,
)
from novacontrol.planning.candidates import PlanningBudget
from novacontrol.planning.estimation import OutcomeEstimator
from novacontrol.planning.goal_manager import GoalManager, JsonGoalRepository
from novacontrol.planning.goals import SuccessCondition, Task
from novacontrol.planning.grounding import StateGroundingService
from novacontrol.planning.policy import ActionPolicy
from novacontrol.planning.ranking import PlanRanker
# ── Phase 25: embodied agents and controlled environments ───────────────
# Imported here because it COMPOSES the layers above rather than adding its own:
# an action is selected by Phase 24's goal planner, planned and authorized by
# its action policy, executed by this application's ONE step runner, verified by
# the same verification engine, remembered as a Phase 22 world fact, announced on
# the SAME bus and recorded on the SAME audit trail. This package owns the
# session, the environment adapter and the input door — nothing else.
from novacontrol.embodied import (
    ENVIRONMENT_INPUT,
    EmbodiedManager,
    capability_table_rows as embodied_capability_rows,
    register_embodied_capabilities,
)
# ── Phase 26: generalization, ARC-style reasoning and intelligence evaluation ─
# Imported here because it MEASURES the layers above rather than adding a
# capability beside them: a task is solved by the bounded operator library, the
# answer is checked by the same deterministic-verifier shape Phase 8 established,
# the runs are announced on the SAME bus and registered on the SAME capability
# registry, and the game-evaluation contracts read Phase 25's own session
# records. This package owns the corpus, the splits and the numbers — nothing
# else, and it never trains anything.
from novacontrol.generalization import (
    OPERATORS,
    Difficulty,
    GeneralizationManager,
    GRID_RULES_SUPPORTED,
    MAX_DEPTH,
    Split,
    capability_table_rows as generalization_capability_rows,
    contracts_payload as generalization_game_contracts,
    evaluate_embodied_sessions,
    register_generalization_capabilities,
)
from novacontrol.reliability import (
    PermissionManager,
    TaskController,
    TaskSnapshot,
    TaskState,
    VerificationEngine,
)
# Aliased on purpose. Two recovery engines exist and they work at different
# levels: ``agentcore.RecoveryEngine`` (imported below) diagnoses a failed
# AGENT ACTION against a fresh UI state, while this one recovers a PLAN STEP
# under the plan's retry policy and its verification. Importing it under its
# own name would shadow the agentcore one for the orchestrator wiring.
from novacontrol.reliability import RecoveryEngine as StepRecoveryEngine
from novacontrol.plugins import PluginManager, PluginMarketplaceModule
from novacontrol.projects import ProjectManager
from novacontrol.scheduler import InMemoryScheduler
from novacontrol.self_improvement import CodeChange, SelfImprovementEngine
from novacontrol.self_management import (
    AutonomyMode,
    ConfigurationManager,
    HealthCollector,
    IncidentManager,
    MaintenanceService,
    RecoveryAction,
    RecoveryManager,
    RecoveryRegistry,
    SelfManagementService,
)
from novacontrol.business import BusinessOpportunityService
from novacontrol.business.agent import build_business_agent
from novacontrol.product import ProductModule, ProductService, build_product_agent
from novacontrol.customer import (
    CustomerModule,
    CustomerService,
    build_customer_agent,
)
from novacontrol.finops import (
    FinanceModule,
    FinOpsService,
    build_finance_agent,
)
from novacontrol.portfolio import (
    PortfolioModule,
    PortfolioService,
    build_portfolio_agent,
)
from novacontrol.settings import BRAIN_MODES, SettingsManager
from novacontrol.skills import (
    DEFAULT_SKILL_SCOPE,
    Skill,
    SkillObservation,
    SkillRegistry,
    SkillService,
    SkillStep,
    SkillStepKind,
    StepOutcome,
)
from novacontrol.tasks import TaskCenter, TaskRecordStatus
from novacontrol.telemetry.hardware import HardwareTelemetry

# ── Phase 14: optimization, resource governance and self-diagnostics ─────
# Imported together because they are wired together: the privacy policy is the
# one authority on outbound traffic, the governor reads the same monitor the
# model manager consults, the cost estimator attaches an estimate to a
# decision, and the diagnostic manager reports on all of them.
from novacontrol.core.diagnostics import HealthState
from novacontrol.decision.cost import TaskCostEstimator
from novacontrol.diagnostics import DiagnosticManager, DiagnosticResult
from novacontrol.models.hardware import HardwareMonitor, gpu_memory_bytes
from novacontrol.optimization.benchmark import (
    BenchmarkCompletion,
    JsonlBenchmarkStore,
    ModelBenchmarking,
)
from novacontrol.optimization.governor import GovernorThresholds, ResourceGovernor
from novacontrol.optimization.models import (
    ExecutionMode,
    PrivacyAction,
    PrivacyControls,
    ResourceLevel,
)
from novacontrol.optimization.privacy import PrivacyPolicy
from novacontrol.decision.providers import (
    DecisionProvider,
    PrivacyGatedDecisionProvider,
)
from novacontrol.tools import (
    FunctionTool,
    OutputNormalizer,
    ToolExecutor,
    ToolModule,
    ToolParameter,
    ToolRegistry,
    ToolRequest,
    ToolResultCache,
    ToolRetriever,
    ToolSchema,
    ToolSelector,
    ToolStatus,
    build_tool_catalog,
    tool_descriptions,
)
# ── Phase 21: real-time perception and abstraction ───────────────────────
# Imported beside the vision layer because it EXTENDS it: the same
# ``VisionManager`` answers the deep questions, the same OCR chain reads text
# first, and a screen frame arrives through the same approval-gated capture.
from novacontrol.perception import (
    CameraFrameSource,
    PerceptionEngine,
    PerceptionResourceGate,
    ScreenFrameSource,
    register_perception_capabilities,
)
from novacontrol.vision import (
    NullVisionProvider,
    VisionManager,
    VisionModule,
    VisionProvider,
    VisionRequest,
    VisionResult,
    VisionTaskKind,
    task_for_question,
)
from novacontrol.vision.providers import build_vision_provider as build_vision_pipeline_provider
from novacontrol.voice import VoiceModule
# ── Phase 23: interactive learning and exploration ──────────────────────
# Imported beside the world model because it CONSUMES it: the read-only world
# environment is a window onto Phase 22's state, and the phase's whole point is
# that it OBSERVES that state and never writes it.
from novacontrol.interactive import (
    EnvironmentRegistry,
    InteractiveLearningManager,
    JsonLearningRepository,
    LearningPolicy,
    MatchingPolicy,
    SafetyGate,
    WorldStateEnvironment,
    available_strategies as learning_strategies,
    builtin_environments,
    environment_from_spec,
    strategy_by_name,
)
from novacontrol.interactive.capabilities import register_learning_capabilities
# ── Phase 22: world model, memory and state reasoning ────────────────────
# Imported beside the perception layer because it CONSUMES it: a Phase 21
# result becomes a normalized observation, Phase 21's spatial arithmetic is
# what decides a geometric relation, and the state is persisted through the
# SAME JsonStateStore every other subsystem uses.
from novacontrol.world import (
    JsonWorldRepository,
    WorldModelEngine,
    WorldRetentionPolicy,
    register_world_capabilities,
)
from novacontrol.world.estimation import EstimationPolicy
from novacontrol.world.prediction import (
    NoPredictionProvider,
    PredictionService,
    RuleProjectionProvider,
)

_APPROVAL_TTL_SECONDS = 300.0  # A planned desktop action must be approved within 5 minutes.

#: The lifecycle fields a session LIST row carries. The record — the objective's
#: outcome, the observation, the trajectory, the evaluation — stays on the
#: single-session view: a list is an operator surface, so it publishes no
#: session content.
_EMBODIED_SESSION_ROW_FIELDS: tuple[str, ...] = (
    "session_id",
    "environment_id",
    "scenario",
    "status",
    "reason",
    "goal_id",
    "actions_taken",
    "observations_taken",
    "replans_used",
    "recoveries",
    "needs_revalidation",
    "released",
    "created_at",
    "updated_at",
    "started_at",
    "finished_at",
    "terminal",
)

# "Look at the screen" with no question in it. These phrases are the
# INSTRUCTION to capture, not a question about the capture, so passing them to
# the vision model would ask it to answer the words the user already used to
# ask for the picture. Anything more specific is a real question and travels.
_VISION_BARE_LOOK = re.compile(
    r"^\s*(?:please\s+)?(?:can you\s+|could you\s+|would you\s+)?"
    r"(?:look at|check|see|analy[sz]e|describe|read|what(?:'s| is) on|what do you see on)"
    r"(?: the)?(?: my)?(?: current)?(?: screen| screenshot| image| picture| window| desktop)"
    r"[\s.!?]*$"
)

# Which live metrics each status intent needs. Deliberately per-intent: asking
# "how much RAM do I have" must not pay for a GPU or network probe.
_STATUS_METRICS: dict[str, tuple[str, ...]] = {
    "memory_status": ("memory",),
    "cpu_status": ("cpu",),
    "gpu_status": ("gpu",),
    "battery_status": ("battery",),
    "network_status": ("network",),
    "system_status": ("cpu", "memory", "storage", "battery", "uptime"),
}

# Which intent's sentence describes each metric. A request that named several
# metrics ("check my RAM and CPU") reads them all from one probe and answers
# each in the sentence that intent already owns, rather than inventing a
# combined format for a case the single-metric paths must keep unchanged.
_METRIC_KINDS: dict[str, str] = {
    "memory": "memory_status",
    "cpu": "cpu_status",
    "gpu": "gpu_status",
    "battery": "battery_status",
    "network": "network_status",
}

#: Reader attribute for each metric intent — the inverse of the map above, so a
#: plan step that names an intent ("memory_status") can read the right probe
#: ("memory") without a second lookup table to keep in step.
_READER_FOR_INTENT: dict[str, str] = {kind: name for name, kind in _METRIC_KINDS.items()}


# ──────────────────────────────────────────────────────────────────────────
# Phase 4: what a plan step may ask to have checked
# ──────────────────────────────────────────────────────────────────────────


def _metric_read_check(spec: VerificationSpec, output: Mapping[str, Any]) -> tuple[bool, str]:
    """Did the reading actually report a reading?

    A metric that is unavailable IS a successful reading when the failure is
    stated: a GPU-less machine answering "there is no GPU" has answered the
    question. What fails this check is a reading that reports neither a value
    nor a reason — silence dressed up as a measurement.
    """
    readings = output.get("metrics")
    if not isinstance(readings, dict) or not readings:
        return False, "the step reported no readings at all"
    silent = [
        str(name)
        for name, value in readings.items()
        if not isinstance(value, dict) or "available" not in value
    ]
    if silent:
        return False, f"these readings report neither a value nor a reason: {', '.join(silent)}"
    return True, "every reading reports either a value or why it could not be measured"


#: The named checks this installation can perform for a plan. A plan may ask
#: for one by name; a name that is not here is reported INCONCLUSIVE, never
#: assumed to have passed.
def _automation_scheduled_check(
    spec: VerificationSpec, output: Mapping[str, Any]
) -> tuple[bool, str]:
    """Is there an automation, and does it know when it next runs?

    Two facts, both required: an automation id (something was stored) and a next
    execution time (it will actually fire). A stored task with no next run is a
    task that was filed rather than scheduled, and reporting that as a pass is
    how a "reminder at 6 PM" quietly never happens.
    """
    del spec
    automation_id = str(output.get("automation_id") or "")
    next_run = str(output.get("next_run_at") or "")
    if not automation_id:
        return False, "no automation was stored"
    if not next_run:
        return False, (
            f"automation {automation_id} was stored without a next execution time, "
            "so nothing will run"
        )
    return True, f"automation {automation_id} is stored to run next at {next_run}"


def _automation_run_check(
    spec: VerificationSpec, output: Mapping[str, Any]
) -> tuple[bool, str]:
    """Did the automation's request actually complete?

    A denial or a skipped condition is reported as a FAILED check with the
    reason, not as an unverified pass: the step was to run the automation, and
    saying it ran when it did not is the failure this whole layer exists to
    prevent.
    """
    del spec
    status = str(output.get("status") or "")
    detail = str(output.get("detail") or "").strip()
    if status == AutomationRunStatus.COMPLETED.value:
        return True, "the automation's request completed"
    if status in {
        AutomationRunStatus.FAILED.value,
        AutomationRunStatus.DENIED.value,
        AutomationRunStatus.SKIPPED.value,
    }:
        return False, f"the run was {status}" + (f": {detail}" if detail else "")
    return False, "the run reported no status"


_PLAN_VERIFICATIONS: dict[
    str, Callable[[VerificationSpec, Mapping[str, Any]], tuple[bool, str]]
] = {
    "metric_read": _metric_read_check,
    # Phase 13: the two checks a scheduled task's steps are verified by. They read
    # the step's own output, which is the automation the step created or the run
    # it performed — evidence from the thing that happened, not a restatement of
    # the step's intent.
    "automation_scheduled": _automation_scheduled_check,
    "automation_run": _automation_run_check,
}

#: The two conditions a request may state in words, and the phrases that state
#: them. Read literally and removed from the stored request: a condition is part
#: of the request's MEANING, not part of the work that will run.
_TESTS_CONDITION = re.compile(r"\bif\s+(?:the\s+)?tests?\s+pass(?:es)?\b[,\s]*", re.I)
_PATH_CONDITION = re.compile(
    r"\bif\s+(['\"]?)([^'\"]+?)\1\s+exists\b[,\s]*", re.I
)
_LEADING_GLUE = re.compile(
    r"^(?:,|;|\.|:|-|\bthen\b|\bthat\b|\band\b|\bplease\b)\s*", re.I
)


def _tidy_request(text: str) -> str:
    """Whitespace and leading punctuation removed after a phrase was taken out."""
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    while True:
        trimmed = _LEADING_GLUE.sub("", cleaned).strip()
        if trimmed == cleaned:
            break
        cleaned = trimmed
    return cleaned.strip(" ,;.:-")


def _automation_name(request: str) -> str:
    """A short label for a stored automation, taken from the request itself."""
    text = " ".join(str(request or "").split())
    if len(text) <= 48:
        return text
    return text[:47].rstrip() + "\u2026"


def _audit_plan_steps(data: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    """A request's plan as audit rows, joined to what each step ENDED UP as.

    The plan and the outcome are two halves of one fact, and neither is
    sufficient: the plan says what was intended (action, tool, effect) and the
    state says what happened (status, whether it verified, why it failed). Rows
    are joined by step id, which is the same id in both.
    """
    plan = data.get("plan")
    steps = plan.get("steps") if isinstance(plan, Mapping) else None
    if not isinstance(steps, Sequence) or isinstance(steps, (str, bytes)):
        return ()
    state = data.get("state")
    outcomes = state.get("steps") if isinstance(state, Mapping) else None
    outcomes = outcomes if isinstance(outcomes, Mapping) else {}
    rows: list[dict[str, Any]] = []
    for step in steps:
        if not isinstance(step, Mapping):
            continue
        step_id = str(step.get("step_id") or step.get("id") or "")
        outcome = outcomes.get(step_id)
        outcome = outcome if isinstance(outcome, Mapping) else {}
        error = outcome.get("error")
        message = ""
        if isinstance(error, Mapping):
            message = str(error.get("message") or error.get("kind") or "")
        rows.append(
            {
                "step_id": step_id,
                "title": str(step.get("title", "")),
                "action": str(step.get("action", "")),
                "tool": str(step.get("tool", "")),
                "effect": str(step.get("effect", "")),
                "status": str(outcome.get("status", step.get("status", ""))),
                "verified": bool(outcome.get("verified", False)),
                "verification": str(outcome.get("verification_result", "")),
                "attempts": int(outcome.get("attempts", 0) or 0),
                "error": message,
                "recovery": [str(item) for item in outcome.get("recovery") or ()],
            }
        )
    return tuple(rows)


def _audit_verification(
    data: Mapping[str, Any], plan_steps: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """What was checked, and what was NOT — the two halves that matter.

    ``unverified`` is reported rather than omitted: a run whose steps finished
    without any check passing is exactly the run an operator needs to hear about.
    """
    state = data.get("state")
    state = state if isinstance(state, Mapping) else {}
    return {
        "executed": bool(state.get("executed", False)),
        "verified": bool(state.get("verified", False)),
        "unverified_steps": [str(item) for item in state.get("unverified_steps") or ()],
        "steps": {
            str(row.get("step_id")): str(row.get("verification") or "")
            for row in plan_steps
        },
        "verified_steps": [
            str(row.get("step_id")) for row in plan_steps if row.get("verified")
        ],
    }


def _audit_permission_decisions(
    plan_steps: Sequence[Mapping[str, Any]]
) -> tuple[dict[str, Any], ...]:
    """One entry per step the permission layer had a say in.

    Read from where the decisions are OBSERVABLE at this layer: a step that ran
    was allowed, and a step that was refused says why. Nothing is inferred about
    the layers nobody recorded — an audit trail that guesses is worse than one
    that is short.
    """
    decisions: list[dict[str, Any]] = []
    for row in plan_steps:
        status = str(row.get("status") or "")
        if status in ("denied", "blocked"):
            decisions.append(
                {
                    "step_id": row.get("step_id", ""),
                    "action": row.get("action", ""),
                    "tool": row.get("tool", ""),
                    "allow": False,
                    "reason": row.get("error") or "the step was not approved",
                }
            )
        elif status in ("completed", "failed", "unverified"):
            decisions.append(
                {
                    "step_id": row.get("step_id", ""),
                    "action": row.get("action", ""),
                    "tool": row.get("tool", ""),
                    "allow": True,
                    "reason": "",
                }
            )
    return tuple(decisions)

#: Lines in captured output that name a failure worth reporting back.
_FAILURE_LINE = re.compile(
    r"\b(fail(?:ed|ure|ures|ing)?|error|assert\w*|traceback|exception)\b", re.I
)

#: Which request is currently being served, as a context variable. Every event
#: the work underneath a request causes — a tool call, a check, a recovery —
#: carries the REQUEST's correlation id because of it, so one thread of work can
#: be followed end to end instead of arriving as unrelated announcements.
#:
#: Deliberately never reset inside the request: ``asyncio`` copies the context
#: when a task is created, so work STARTED by a request keeps its id (which is
#: correct — that work is the request's), while work started outside any request
#: sees the empty default.
_CURRENT_REQUEST: ContextVar[str] = ContextVar("novacontrol_current_request", default="")

#: Which automation caused the request being served, when one did. A context
#: variable for the same reason ``_CURRENT_REQUEST`` is one: the audit row is
#: written deep inside the request path, and threading "this run belongs to
#: automation X" through the planner, the executor and the tool layer to get it
#: there would make every one of them know about the scheduler.
_CURRENT_AUTOMATION: ContextVar[str] = ContextVar("novacontrol_current_automation", default="")

#: The model roles a capability may require, mapped to the model capability that
#: answers them. A role is spelled the way a capability declares it
#: (``required_models=("chat",)``), and the mapping lives here so the two
#: spellings cannot drift into two vocabularies.
_MODEL_ROLE_CAPABILITIES: dict[str, ModelCapability] = {
    "chat": ModelCapability.TEXT,
    "text": ModelCapability.TEXT,
    "reasoning": ModelCapability.REASONING,
    "coding": ModelCapability.CODING,
    "vision": ModelCapability.VISION,
    "tools": ModelCapability.TOOL_CALLING,
    "tool_calling": ModelCapability.TOOL_CALLING,
    "structured_output": ModelCapability.STRUCTURED_OUTPUT,
    "embeddings": ModelCapability.EMBEDDINGS,
}


# ──────────────────────────────────────────────────────────────────────────
# Phase 4: the describing steps a plan implies
# ──────────────────────────────────────────────────────────────────────────


def _collect_step_output(step: PlanStep, context: StepContext) -> dict[str, Any]:
    """Capture what the step this one depends on produced.

    Collecting is a step of its own because the output must be captured ONCE
    and named: a plan that re-ran a command to look at its output again would be
    a plan that ran the command twice.
    """
    upstream = context.output_of(step.depends_on)
    text = str(upstream.get("stdout") or upstream.get("output") or upstream.get("summary") or "")
    exit_code = upstream.get("exit_code")
    detail = f"Captured {len(text)} characters of output"
    if exit_code is not None:
        detail = f"{detail} (exit code {exit_code})"
    return {
        "summary": f"{detail}.",
        "captured": text,
        "exit_code": exit_code,
        "from": list(step.depends_on),
        # The state that was observed is the output itself; "changed" is what
        # the state verification reads, so it says whether anything arrived.
        "changed": bool(text) or exit_code is not None,
    }


def _analyze_step_output(step: PlanStep, context: StepContext) -> dict[str, Any]:
    """Read the captured output and name what failed — deterministically.

    No model is involved, and none is needed: a test log says which tests
    failed, and matching the lines that say so is both faster and checkable.
    When nothing matches, that is reported as what it is rather than as a clean
    bill of health.
    """
    upstream = context.output_of(step.depends_on)
    text = str(upstream.get("captured") or "")
    exit_code = upstream.get("exit_code")
    failures = [line.strip() for line in text.splitlines() if _FAILURE_LINE.search(line)][:20]
    if not text:
        summary = "There was no captured output to analyse."
    elif failures:
        sample = "; ".join(failures[:5])
        summary = f"{len(failures)} line(s) look like failures: {sample}"
    elif exit_code == 0:
        summary = "The command exited 0 and nothing in its output looks like a failure."
    else:
        summary = (
            f"The command exited {exit_code}, but no failing line was recognised "
            "in its output."
        )
    return {"summary": summary, "failures": failures, "exit_code": exit_code}


def _summarize_step_output(step: PlanStep, context: StepContext) -> dict[str, Any]:
    """The last step: say what happened, from what the earlier steps reported."""
    upstream = context.output_of(step.depends_on)
    summary = str(upstream.get("summary") or "")
    if not summary:
        summary = "The plan finished without producing anything to report."
    return {
        "summary": summary,
        "answer": summary,
        "steps_reported": len(context.outputs),
    }


#: Depth and breadth caps for the bounded project search. A "find my project"
#: step must not walk an entire home directory: it looks in the places projects
#: actually live, to a shallow depth, and reports honestly when it finds nothing.
_PROJECT_SEARCH_DEPTH = 3
_PROJECT_SEARCH_VISITS = 4000
_PROJECT_SEARCH_SKIP = frozenset(
    {"node_modules", ".git", ".venv", "venv", "__pycache__", ".kilo", "site-packages"}
)


def _command_with_resolved_references(understanding: object, text: str) -> str:
    """``text`` with a context-resolved reference restated as its real target.

    "open it" is a sentence about a pronoun. The reading resolves the pronoun
    (application=chrome) and records WHICH words were references; the desktop
    and browser parsers cannot resolve anything, so planning the raw words
    launches a program called "it". Only a request that IS the reference is
    restated: a chain keeps its own words, because one template cannot carry
    its other clauses.
    """
    if not isinstance(understanding, dict) or not understanding.get("references"):
        return text
    template = _REFERENCE_COMMANDS.get(str(understanding.get("intent") or ""))
    if template is None:
        return text
    phrase, key = template
    entities = understanding.get("entities")
    target = str(entities.get(key) or "").strip() if isinstance(entities, dict) else ""
    if not target:
        return text
    normalized = str(understanding.get("normalized_input") or text).strip().lower()
    if " and " in normalized:
        return text
    return phrase.format(**{key: target})


#: Intents whose target the reading may have RESOLVED from context ("open it"),
#: restated as a command the native parsers accept. The resolution happens in
#: the understanding layer, so these templates are the only thing that carries
#: it into planning.
_REFERENCE_COMMANDS: dict[str, tuple[str, str]] = {
    IntentName.OPEN_APPLICATION.value: ("open {application}", "application"),
    IntentName.CLOSE_APPLICATION.value: ("close {application}", "application"),
    IntentName.OPEN_FOLDER.value: ("open folder {folder}", "folder"),
    IntentName.NAVIGATE.value: ("navigate to {url}", "url"),
    IntentName.SEARCH_WEB.value: ("search the web for {query}", "query"),
}


#: How long a plan's own command may run before it is stopped. A real project's
#: suite is the slow case, so it gets the longer bound; both are hard
#: wall-clock limits, so a hung command cannot hold the run open forever.
_TEST_TIMEOUT_SECONDS = 600.0
_COMMAND_TIMEOUT_SECONDS = 120.0
#: How much of a command's output travels with the result. The analysis step
#: reads the END of a log (a test summary is there), so the tail is kept.
_OUTPUT_TAIL_CHARS = 8000


def _argv_for_command(command: str) -> list[str]:
    """The literal argv a shell command names, split WITHOUT a shell.

    The no-shell invariant holds here too: a command a plan asked for becomes
    tokens executed exec-form, so a metacharacter cannot chain a second command
    past the one that was approved. Windows quoting is not POSIX quoting, so
    the split follows the platform it runs on.
    """
    return shlex.split(command, posix=os.name != "nt")


def _test_argv(project: str, scope: str) -> tuple[list[str], str] | None:
    """The argv that runs ``project``'s tests, or None when none is recognisable.

    The recognition rule itself lives with the developer agent
    (`novacontrol.agents.developer.recognise_test_command`), so the planning path
    and the specialist agent cannot disagree about what this project's tests are
    — a Node project gets ``npm test`` from both, a Python project gets pytest
    from the interpreter that owns this process, and anything else is reported as
    unrecognised instead of guessed at. This wrapper keeps the (argv, label) pair
    the callers here use.
    """
    recognised = recognise_test_command(project, scope=scope)
    if recognised is None:
        return None
    return [*recognised.argv], recognised.label


def _output_tail(text: str) -> str:
    """The last part of a command's output — where a test summary lives."""
    if len(text) <= _OUTPUT_TAIL_CHARS:
        return text
    return "...\n" + text[-_OUTPUT_TAIL_CHARS:]


async def _run_approved_process(
    argv: Sequence[str], *, cwd: str, timeout: float
) -> tuple[int, str, str]:
    """Run one already-approved command exec-form and capture its output."""
    try:
        process = await asyncio.create_subprocess_exec(
            *argv,
            cwd=cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"{argv[0]!r} is not installed, so the command could not run."
        ) from exc
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except TimeoutError:
        process.kill()
        await process.wait()
        raise RuntimeError(
            f"The command did not finish within {timeout:g} seconds and was stopped."
        ) from None
    return (
        int(process.returncode or 0),
        _output_tail((stdout or b"").decode("utf-8", errors="replace")),
        _output_tail((stderr or b"").decode("utf-8", errors="replace")),
    )


def _find_project_directory(name: str) -> str | None:
    """Find a directory whose name matches ``name``, in the usual places."""
    needle = name.strip().lower()
    if not needle:
        return None
    home = Path.home()
    roots = [
        Path.cwd(),
        home / "Desktop",
        home / "OneDrive" / "Desktop",
        home / "Documents",
        home / "projects",
        home / "source",
        home / "repos",
    ]
    visited = 0
    for root in roots:
        if not root.is_dir():
            continue
        if needle in root.name.lower():
            return str(root)
        queue: list[tuple[Path, int]] = [(root, 0)]
        while queue:
            current, depth = queue.pop(0)
            if depth >= _PROJECT_SEARCH_DEPTH:
                continue
            try:
                entries = sorted(current.iterdir())
            except OSError:
                continue
            for entry in entries:
                visited += 1
                if visited > _PROJECT_SEARCH_VISITS:
                    return None
                if not entry.is_dir() or entry.name.startswith("."):
                    continue
                if entry.name in _PROJECT_SEARCH_SKIP:
                    continue
                if needle in entry.name.lower():
                    return str(entry)
                queue.append((entry, depth + 1))
    return None


def _escalation_text(goal: str, workflow: WorkflowResult) -> str:
    """What is said when a run needs reasoning and no model is configured."""
    head = f'I could not finish "{goal}" on this machine.'
    body = "\n".join(
        f"- {step_id}: {message}" for step_id, message in workflow.errors.items()
    )
    return (
        f"{head}\n{body or f'- {workflow.summary}'}\n"
        "This step needs reasoning I cannot do locally, so it is reported rather than guessed at."
    )


def _escalation_prompt(
    goal: str,
    workflow: WorkflowResult,
    tools: Sequence[Mapping[str, Any]] = (),
) -> str:
    """The question handed to the model when a plan fails for want of reasoning.

    ``tools`` is the DISCOVERED shortlist for this goal, never the whole tool
    list: a model asked to choose between every tool a system owns picks by name
    recognition, and the names say least about what a request meant. An empty
    shortlist is stated as such rather than left to be inferred from silence —
    "no tool fits this" is information the model needs.
    """
    details = "\n".join(
        f"- {step_id}: {message}" for step_id, message in workflow.errors.items()
    )
    if tools:
        lines = []
        for entry in tools:
            availability = "available" if entry.get("available") else "not installed"
            arguments = ", ".join(entry.get("parameters", {})) or "no arguments"
            lines.append(
                f"- {entry.get('name')}: {entry.get('description')} "
                f"({availability}; takes: {arguments})"
            )
        tool_section = "Tools that could carry this out:\n" + "\n".join(lines) + "\n"
    else:
        tool_section = (
            "No tool in this installation fits this goal, so say so if that is the cause.\n"
        )
    return (
        "A plan I was executing failed, and the failure needs reasoning rather than another try.\n"
        f"Goal: {goal}\n"
        f"What happened:\n{details or workflow.summary}\n"
        f"{tool_section}"
        "Explain the most likely cause and the smallest change that would let this goal succeed. "
        "Be specific and brief."
    )


def _status_message(kind: str, metric_names: tuple[str, ...], readings: dict[str, Any]) -> str:
    """One sentence per metric the request named — deterministically.

    A single metric keeps the exact sentence it always had; several are joined
    in the order the user said them, because "you're using 10.9 GB of RAM. CPU
    usage is 31% right now." answers both halves of the question that the
    one-metric path used to answer halfway.
    """
    kinds = [_METRIC_KINDS[name] for name in metric_names if name in _METRIC_KINDS]
    if len(kinds) <= 1:
        return _system_status_message(kind, readings)
    return " ".join(_system_status_message(item, readings) for item in kinds)


def _format_gigabytes(value: object) -> str:
    """Human GB, or 'unknown' — never a confident 0 for an unmeasured value."""
    if not isinstance(value, (int, float)):
        return "unknown"
    return f"{float(value) / 1024 ** 3:.1f} GB"


def _unavailable(subject: str, metric: dict[str, Any]) -> str:
    reason = str(metric.get("reason") or "the operating system did not report it")
    return f"I couldn't measure {subject}: {reason}."


def _system_status_message(kind: str, metrics: dict[str, Any]) -> str:
    """Turn measured metrics into ONE sentence, deterministically.

    This is response generation without a model, which is the point: the figure
    came from the machine, so the sentence about it should not be paraphrased by
    something that never measured it.
    """
    if kind == "memory_status":
        metric = metrics.get("memory") or {}
        if metric.get("available"):
            return (
                f"You're currently using {_format_gigabytes(metric.get('used_bytes'))} of "
                f"{_format_gigabytes(metric.get('total_bytes'))} RAM ({metric.get('percent')}%)."
            )
        return _unavailable("memory usage", metric)
    if kind == "cpu_status":
        metric = metrics.get("cpu") or {}
        if metric.get("available"):
            return f"CPU usage is {metric.get('percent')}% right now."
        return _unavailable("CPU usage", metric)
    if kind == "gpu_status":
        metric = metrics.get("gpu") or {}
        name = str(metric.get("name") or "the GPU")
        if metric.get("available"):
            gpu_memory = metric.get("memory") or {}
            detail = ""
            if gpu_memory.get("available") and gpu_memory.get("used_bytes"):
                detail = f", using {_format_gigabytes(gpu_memory.get('used_bytes'))} of GPU memory"
            return f"{name} is at {metric.get('percent')}% utilization{detail}."
        if metric.get("name"):
            return f"This machine has {metric['name']}, but its utilization could not be measured."
        return _unavailable("GPU usage", metric)
    if kind == "battery_status":
        metric = metrics.get("battery") or {}
        if metric.get("available"):
            if metric.get("charging"):
                state = "charging"
            elif metric.get("on_ac"):
                state = "plugged in"
            else:
                state = "running on battery"
            return f"The battery is at {metric.get('percent')}% and {state}."
        return _unavailable("the battery", metric)
    if kind == "network_status":
        metric = metrics.get("network") or {}
        if metric.get("available"):
            if metric.get("rate_available"):
                download = float(metric.get("download_bps") or 0) / 1024
                upload = float(metric.get("upload_bps") or 0) / 1024
                return f"The network is up — {download:.0f} KB/s down and {upload:.0f} KB/s up."
            return "The network is up; transfer rates are still being measured."
        return _unavailable("the network", metric)
    parts: list[str] = []
    memory = metrics.get("memory") or {}
    if memory.get("available"):
        parts.append(f"RAM {memory.get('percent')}%")
    cpu = metrics.get("cpu") or {}
    if cpu.get("available"):
        parts.append(f"CPU {cpu.get('percent')}%")
    storage = metrics.get("storage") or {}
    if storage.get("available"):
        parts.append(f"disk {storage.get('percent')}% used")
    battery = metrics.get("battery") or {}
    if battery.get("available"):
        parts.append(f"battery {battery.get('percent')}%")
    uptime = metrics.get("uptime") or {}
    if uptime.get("available"):
        parts.append(f"up {float(uptime.get('seconds') or 0) / 3600:.1f} h")
    if not parts:
        return "I couldn't measure any system metric on this machine."
    return "System status: " + ", ".join(parts) + "."


def _nlu_payload(
    understanding: Any,
    understood: UnderstandResult,
    decision: BrainDecision,
    brain: NovaBrain,
    layer: Decision | None = None,
) -> dict[str, Any]:
    """Safe operational metadata about how the request was understood.

    This is what a status surface renders ("Understanding: Fast NLU / Intent:
    open_application / Confidence: 97% / Model: None"). It carries NO model
    reasoning — only the chosen component, the resolved intent, the measured
    confidence and latency, and what the request needs next.
    """
    route = str(understanding.decision.get("route", ""))
    escalated = bool(understanding.requires_llm)
    return {
        "understanding": str(understanding.decision.get("understanding", understood.strategy)),
        "intent": understanding.intent.value,
        "goal": understanding.goal,
        "confidence": round(understanding.confidence, 3),
        "route": route,
        "reason": str(understanding.decision.get("reason", "")),
        "model": (brain.model_name or brain.provider_name) if escalated else "",
        "latency_ms": round(understanding.latency_ms, 3),
        "requires_llm": understanding.requires_llm,
        "requires_vision": understanding.requires_vision,
        "requires_web": understanding.requires_web,
        "requires_tools": understanding.requires_tools,
        "requires_confirmation": understanding.requires_confirmation,
        "handler": decision.intent.value,
        "handler_reason": decision.reason,
        # What the DECISION layer chose to do about the understanding above:
        # the route, the executor key it resolved to, what the work therefore
        # needs, and a templated sentence. Safe operational metadata only — the
        # same fields the status surface reads, never reasoning.
        "decision": layer.to_dict() if layer is not None else {},
        # The id the telemetry record carries, so what the client sees and what
        # the outcome is reported against are the same request.
        "request_id": request_id_for(understanding.id),
    }


def _embodied_session_row(session: Any) -> dict[str, Any]:
    """One EMBODIED session list row: the lifecycle state, and nothing heavier."""
    payload = session.to_dict()
    return {key: payload[key] for key in _EMBODIED_SESSION_ROW_FIELDS}


@dataclass(frozen=True, slots=True)
class ApplicationResponse:
    route: str
    intent: str
    summary: str
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        # One flat, self-describing envelope: route/intent tell the client which
        # page to render, summary is the answer text, and `data` is the handler
        # payload directly. The handler payload is never nested again under a
        # `payload` key — renderers unwrap the single `data` field or read the
        # top-level summary, never probe for arbitrary nesting.
        return {"route": self.route, "intent": self.intent, "summary": self.summary, "data": self.payload}


_Handler: TypeAlias = Callable[["NovaControlApplication", BrainRequest, str], Coroutine[Any, Any, tuple[str, dict[str, Any]]]]


def _workflow_from_plan(workflow_data: dict[str, Any], *, action_cls: Any, action_type_cls: Any, workflow_cls: Any) -> Any:
    """Rebuild a workflow from the serialized plan stored on the approval token.

    Shared by desktop and browser execution: both serialized plans have the same
    {name, id, actions} shape, only the model classes differ.
    """
    actions = tuple(
        action_cls(
            type=action_type_cls(a["type"]),
            target=a["target"],
            description=a["description"],
            parameters=a.get("parameters", {}),
            id=a["id"],
        )
        for a in workflow_data.get("actions", [])
    )
    return workflow_cls(name=workflow_data["name"], actions=actions, id=workflow_data["id"])


def _workflow_classes_for_family(family: str) -> tuple[Any, Any, Any] | None:
    """Model classes for a serialized plan's device family (None = unknown)."""
    if family == "desktop":
        from novacontrol.desktop.models import DesktopAction, DesktopActionType, DesktopWorkflow
        return DesktopAction, DesktopActionType, DesktopWorkflow
    if family == "browser":
        from novacontrol.browser.models import BrowserAction, BrowserActionType, BrowserWorkflow
        return BrowserAction, BrowserActionType, BrowserWorkflow
    if family == "phone":
        from novacontrol.phone.models import PhoneAction, PhoneActionType, PhoneWorkflow
        return PhoneAction, PhoneActionType, PhoneWorkflow
    return None


def _summarize_search_results(execution_results: list[dict[str, Any]]) -> str:
    """Compose the web-search answer from an executed browser workflow.

    The search plan's extract step (mode=search_results) returns top result
    titles + links; this renders them as the summary so a search execution
    RETURNS AN ANSWER, not just a page load. Empty when the workflow carried
    no search-results payload (plain navigations, failed extracts, noop runs).
    """
    results: list[dict[str, Any]] = []
    for entry in execution_results:
        output = entry.get("output") or {}
        found = output.get("search_results")
        if isinstance(found, list):
            results.extend(found)
    results = [r for r in results if isinstance(r, dict) and (r.get("title") or r.get("url"))]
    if not results:
        return ""
    lines = [f"Top {len(results)} web results:"]
    for index, item in enumerate(results, start=1):
        title = str(item.get("title") or item.get("url") or "Untitled").strip()
        url = str(item.get("url") or "").strip()
        lines.append(f"{index}. {title}" + (f" — {url}" if url else ""))
    return "\n".join(lines)


def _learning_summary_text(report: Mapping[str, Any]) -> str:
    """The words a user reads after a cycle, built only from what was recorded.

    Every line comes from the cycle's own steps, status and limitations: the text
    cannot claim a result the record does not show, which is the same rule the report
    and the metrics follow. No reasoning and no model narration is added here.
    """
    status = str(report.get("status", "") or "unknown")
    environment = str(report.get("environment_id", "") or "")
    simulated = bool(report.get("simulated", False))
    lines = [
        f"Learning objective {status}: {report.get('stop_reason', '')}".strip(),
    ]
    if environment:
        kind = "a simulator" if simulated else "a real environment"
        lines.append(f"Environment: {environment} ({kind}).")
    cycles = report.get("steps") or []
    if cycles:
        lines.append("What happened, in order:")
        for step in cycles:
            kind = str(step.get("kind", ""))
            detail = str(step.get("detail", ""))
            lines.append(f"- {kind}: {detail}")
    rules = report.get("rules") or []
    if rules:
        lines.append("Learned (scoped) rules: " + ", ".join(str(item) for item in rules))
    for limitation in report.get("limitations") or []:
        lines.append(f"Limitation: {limitation}")
    return "\n".join(lines)


def _world_learning_view(world: Any) -> dict[str, Any]:
    """A bounded, content-light summary of the world for the learning environment.

    Counts, a version and an id — never attribute values, entity labels or
    observation content. That is the honest shape for this seam for two reasons: an
    experiment about the world must not end up comparing against somebody's screen
    contents, and a summary is what makes a world-shaped question checkable without
    exporting the world. An unreadable world reports nothing rather than an empty
    dict pretending to be state (the environment turns that into an incomplete
    observation, which is not the same as an empty room).
    """
    try:
        state = world.state()
    except Exception:  # noqa: BLE001 - an unreadable world is not an empty one
        return {}
    try:
        return {
            "entities": len(state.entities),
            "relationships": len(state.relationships),
            "version": state.version,
            "state_id": state.state_id,
        }
    except AttributeError:
        return {}


class _PipelineSkillProvider:
    """Adapts this application's ONE ``SkillService`` to the specialist pipeline.

    The pipeline needs two answers — which validated skill matches a goal, and
    run this one — and both are the service's own. Keeping the adapter in the
    composition root means the agents package never imports the skills package,
    and there is no second catalog, registry, executor or permission table for
    skills: a specialist selecting a skill is selecting from the same library a
    person manages over ``/skills``.
    """

    def __init__(self, application: "NovaControlApplication") -> None:
        self._application = application

    def select(
        self,
        goal: str,
        *,
        inputs: Mapping[str, Any] | None = None,
        skill: str = "",
        limit: int = 5,
    ) -> tuple[Mapping[str, Any], ...]:
        service = getattr(self._application, "skill_service", None)
        if service is None:
            return ()
        try:
            if skill:
                rows: list[Any] = [self._resolve(service, skill)]
            else:
                rows = list(service.retrieve(goal, inputs=inputs, limit=limit))
        except Exception:
            return ()
        out: list[Mapping[str, Any]] = []
        for row in rows:
            if row is None:
                continue
            if isinstance(row, Mapping):
                out.append(dict(row))
            elif hasattr(row, "to_dict"):
                out.append(dict(row.to_dict()))
        return tuple(out)

    @staticmethod
    def _resolve(service: Any, selector: str) -> dict[str, Any] | None:
        """One explicitly requested skill, by id or by name.

        Explicitly naming a skill does not skip the library's checks: the
        compatibility, lifecycle and permission gates still run when it is
        executed, and a refusal is reported as one.
        """
        wanted = str(selector or "").strip().lower()
        if not wanted:
            return None
        for entry in service.catalog.all():
            if wanted in (entry.id.lower(), entry.name.lower()):
                return {
                    "skill_id": entry.id,
                    "name": entry.name,
                    "version": entry.version,
                    "score": 1.0,
                    "lifecycle": entry.lifecycle.value,
                    "compatible": True,
                    "reasons": ["requested explicitly by the task"],
                    "missing_inputs": [],
                    "missing_capabilities": [],
                }
        return None

    async def execute(
        self,
        skill_id: str,
        *,
        goal: str,
        inputs: Mapping[str, Any],
        version: int | None = None,
    ) -> Mapping[str, Any]:
        service = getattr(self._application, "skill_service", None)
        if service is None:
            return {"status": "blocked", "reason": "no skill service is wired"}
        result = await service.execute(
            skill_id,
            inputs=inputs,
            goal=goal,
            version=version,
        )
        if isinstance(result, Mapping):
            return dict(result)
        return {
            "status": "failed",
            "reason": "the skill service returned no execution result",
        }


class NovaControlApplication:
    """Runnable local composition of NovaControl services."""

    _DEFAULT_DATA_DIR = Path("data")
    #: Set by the HTTP factory when this application serves an API; left None in
    #: an embedded process so the health check can honestly report SKIPPED.
    api_surface: Any | None = None
    api_server_started: bool = False

    def __init__(self, *, data_dir: str | Path | None = None) -> None:
        # Configuration is read ONCE, at construction, and the layers below are
        # built from it: a limit that only some paths honour is a limit that is
        # not really there. Environment variables are the override channel, so
        # nothing here needs a code change to be tuned.
        self.config = NovaControlConfig.from_environment()
        # Phase 9.1: the bus that carries the lifecycle vocabulary, with error
        # isolation ON (one broken watcher must not fail the request that
        # announced itself to it) and a bounded history so "what just happened?"
        # is answerable without the durable journal.
        self.event_bus = EventBus(continue_on_error=True, history=200)
        self.runtime = EventDrivenRuntime(self.event_bus)
        # A COPY of the routing table, per application. The class attribute is
        # the declaration; a shared mutable dict would let anyone who registers
        # a handler (or a test that injects one) silently re-route every OTHER
        # application in the process.
        self._HANDLERS = dict(type(self)._HANDLERS)
        # Server-side recent-activity journal: every completed command, research
        # run, and learning cycle lands here, so the web timeline can be seeded
        # once and then fed live from /events/stream — no localStorage, no polling.
        self.activity = RecentActivityLog(limit=50)
        self.data_dir = Path(data_dir) if data_dir is not None else self._DEFAULT_DATA_DIR
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_store = JsonStateStore(self.data_dir)
        # Persisted cloud LLM config (provider/model + the API key) and the
        # picked LOCAL brain model. The store lives in the app's data dir
        # (gitignored runtime state, same as tasks.json) — the key NEVER leaves
        # this machine except to the provider itself, and no API endpoint ever
        # returns it.
        # _cloud_llm_store: JsonStateStore namespace name; read()/write() go
        # through self.state_store.read("cloud_llm") / .write("cloud_llm", …).
        self._cloud_llm_store = self.state_store
        stored_cloud = self._cloud_llm_store.read("cloud_llm") if self._cloud_llm_store is not None else {}
        # Lazy Ollama upgrade: if boot found no LLM, each chat request probes for a
        # freshly started Ollama (rate-limited) and hot-swaps it in — for the brain
        # AND Explore synthesis — without a server restart. The callback resolves
        # self.explore lazily: it fires on a chat request, long after __init__.
        # A picked local model ("local_model") pins the upgrade to that model so
        # the picker's choice survives a lazy Ollama startup.
        self._ollama_reprobe = make_ollama_reprobe(model=str(stored_cloud.get("local_model", "")))
        # Read the persisted brain mode FIRST so the boot provider honors it: a
        # user who switched to scratch must not get one LLM answer before the UI
        # loads. The on_provider_upgrade callback resolves self.explore lazily —
        # it fires on a chat request, long after __init__.
        # Configured vision model (None = OCR/landmarks only). Set BEFORE the
        # desktop runner, VisionController, and agentcore perception are built
        # so boot wiring picks it up; set_vision_llm/clear_vision_llm hot-swap
        # it later through _apply_vision_provider.
        self.settings = (
            SettingsManager.from_dict(self.state_store.read("settings"))
            if self.state_store is not None
            else SettingsManager()
        )
        # ── Phase 14.2/14.3: the ONE privacy policy ──────────────────────────
        # Built before the brain and Explore exist because both are handed it:
        # the brain through _apply_execution_mode (the single cloud switch) and
        # Explore through a predicate, so no research path re-implements a
        # privacy check of its own.
        user_settings = self.settings.settings
        self.privacy = PrivacyPolicy(
            controls=PrivacyControls(
                allow_cloud=user_settings.privacy_allow_cloud,
                allow_external_search=user_settings.privacy_allow_external_search,
                allow_external_tools=user_settings.privacy_allow_external_tools,
                allow_telemetry=user_settings.privacy_allow_telemetry,
                allow_remote_model=user_settings.privacy_allow_remote_model,
                # One redaction intent, two places it applies: the audit trail
                # and this policy read the SAME operator switch.
                sensitive_data_redaction=user_settings.audit_redact_sensitive,
            ),
            mode=user_settings.execution_mode,
        )
        boot_mode = self.settings.settings.brain_mode
        boot_cloud = build_cloud_provider(
            str(stored_cloud.get("provider", "")),
            str(stored_cloud.get("api_key", "")),
            model=str(stored_cloud.get("model", "")),
        ) if stored_cloud.get("provider") and stored_cloud.get("api_key") else None
        # A picked LOCAL brain model ("local_model") re-arms the boot provider
        # pinned to that Ollama model; empty means auto-pick as before.
        boot_local_model = str(stored_cloud.get("local_model", "")).strip()
        boot_local = (
            build_ollama_provider(model=boot_local_model)
            if boot_local_model and not boot_cloud
            else None
        )
        self.brain = NovaBrain(
            completion_provider=build_llm_provider_from_environment(),
            ollama_reprobe=self._ollama_reprobe,
            on_provider_upgrade=self._handle_provider_upgrade,
        )
        if boot_cloud is not None:
            self.brain.set_cloud_provider(boot_cloud)
        elif boot_local is not None:
            self.brain.set_local_provider(boot_local)
        self.brain.set_mode(boot_mode)
        # Server-persisted chat transcript: the SAME thread for every browser,
        # tab, and client — not a per-browser localStorage copy. The UI reads
        # it on load and appends via POST /chat/history; /chat/clear wipes it.
        self.chat_transcript = ChatTranscriptStore(self.state_store)
        memory_store = SqliteMemoryStore(self.data_dir / "memory.sqlite3")
        self.memory = MemoryManager(memory_store)
        # Phase 32: the structured personal knowledge layer shares this SAME
        # manager and SQLite file. It keeps an in-process query index and
        # rebuilds it from the long-term namespace on boot; it is not a second
        # memory system and it owns no separate persistence.
        self.personal_memory = PersonalKnowledgeService(
            self.memory, publish=self._personal_event
        )
        # Phase 33 consumes a bounded, current projection of the SAME Phase 32
        # records. The provider is a callable, so the brain never imports the
        # memory service or gains mutation access to it.
        if hasattr(self.brain, "set_routing_preference_provider"):
            self.brain.set_routing_preference_provider(self._routing_preferences)
        self.self_improvement = SelfImprovementEngine(Path.cwd())
        # Explore publishes its progress on the ONE app-wide bus, so a single
        # activity channel (/events/stream) sees research steps live instead of
        # each request swapping a private bus into the service.
        self.explore = ExploreService(
            completion_provider=self.brain.completion_provider,
            event_bus=self.event_bus,
            # Phase 14.3: research asks the policy HERE, once — search, video
            # search and page reading all sit behind this one predicate, so
            # there is no second privacy check to drift from it.
            external_allowed=lambda: self.privacy.allows(
                PrivacyAction.EXTERNAL_SEARCH
            ),
        )
        # Scratch mode means the local brain everywhere — Chat AND Explore
        # synthesis — while llm/auto keep whatever boot resolved.
        self._sync_explore_provider()
        self.planning = PlanningEngine()
        self.agent_registry = AgentRegistry()
        for agent in build_default_agents():
            self.agent_registry.register(agent)
        self.coordinator = CoordinatorAgent()
        self.tools = ToolRegistry()
        # The executor itself is built once the tool CATALOGUE exists (below):
        # validation, caching and normalization all read the same metadata, so
        # the thing that runs tools is constructed after the thing that
        # describes them.
        # ── Phase 4: the planner and the plan executor ───────────────────────
        # The compiler turns a decision plus a goal into steps that name a tool,
        # an effect, an expected result and a way to be checked. The executor
        # runs them in dependency order and reports what could NOT be verified.
        # Both reach the machine through ONE step runner, which is also the only
        # place a plan can start real work — so there is no route from a plan to
        # an action that skips the approval layer wired below.
        self.plan_compiler = PlanCompiler(
            tool_lookup=self._tool_for_intent_name,
            retry_policy=RetryPolicy(max_attempts=self.config.planning.max_step_attempts),
        )
        # Phase 8.1: the verification ENGINE, not a second verifier. It is a
        # DeterministicVerifier subclass, so every check registered above keeps
        # working; what it adds is a check for the steps that attached none
        # (a write is checked against the file, a command against its exit
        # code) and a per-tool strategy registry for the tools that know how
        # to check themselves. A step that states its own check still wins.
        self.plan_verifier = VerificationEngine(callables=_PLAN_VERIFICATIONS)
        # Step ids this caller has EXPLICITLY approved for the current run. Empty
        # by default: a step that needs confirmation and has not been approved is
        # denied rather than attempted, because silence is not consent.
        self.approved_plan_steps: set[str] = set()
        self.workflow_executor = WorkflowExecutor(
            step_handler=self._run_plan_step,
            verifier=self.plan_verifier,
            retry_policy=RetryPolicy(max_attempts=self.config.planning.max_step_attempts),
            confirmation=self._confirm_plan_step,
            announcer=self._step_announcement,
        )
        # Phase 8.2: recovery around a single action, bounded by the same retry
        # policy the executor uses and verified by the engine above. Its
        # alternatives are filtered against the LIVE tool registry, which is
        # why it is given a question to ask rather than a snapshot taken now —
        # the registry is still empty at this point in startup.
        self.recovery_engine = StepRecoveryEngine(
            retry_policy=RetryPolicy(max_attempts=self.config.planning.max_step_attempts),
            verifier=self.plan_verifier,
            known_tools=lambda: tuple(entry.tool.name for entry in self.tools.list()),
            confirmation_available=True,
        )
        # Phase 8.3/8.4: the task state machines and the pause/resume/cancel
        # controller. Nothing here is wired to a runner yet: a task is only
        # registered by the caller that starts one, so a control command can
        # never act on work this process is not actually doing. Phase 9.1: the
        # state machine's observer is where its transitions reach the bus, so a
        # watcher learns about a pause from the transition itself rather than
        # from whoever happened to issue the command.
        self.task_control = TaskController(observer=self._task_transition)
        self.skills = SkillRegistry()
        self.scheduler = (
            InMemoryScheduler.from_dict(self.state_store.read("scheduler"))
            if self.state_store is not None
            else InMemoryScheduler()
        )
        self.projects = (
            ProjectManager.from_dict(self.state_store.read("projects"))
            if self.state_store is not None
            else ProjectManager()
        )
        self.knowledge = (
            KnowledgeBase.from_dict(self.state_store.read("knowledge"))
            if self.state_store is not None
            else KnowledgeBase()
        )
        self.automation = (
            AutomationManager.from_dict(self.state_store.read("automation"))
            if self.state_store is not None
            else AutomationManager()
        )
        self.tasks = (
            TaskCenter.from_dict(self.state_store.read("tasks"))
            if self.state_store is not None
            else TaskCenter()
        )
        # Phase 27: continual learning and self-improvement. Built from the
        # SAME state store every other subsystem persists through, announced on
        # the SAME bus. It observes work the existing layers already did; it
        # plans nothing, executes nothing and verifies nothing.
        self.continual = self._build_continual_learning()
        self._last_learning: dict[str, str] = {}
        self._continual_suggestion: dict[str, Any] = {}
        self._improvement_previews: dict[str, dict[str, Any]] = {}
        # Server-side approval tokens: token -> {"command", "plan", "expires_at"}. Minted by
        # plan_desktop_command and consumed once by execute_desktop_command. A client can never
        # self-approve: execution requires a token the server itself issued for the exact command.
        self.approval_ttl_seconds = _APPROVAL_TTL_SECONDS
        self._pending_approvals: dict[str, dict[str, Any]] = {}
        # Explicitly configured vision model (None = OCR/landmarks only). The
        # runner/vision/agentic wiring below reads it; set_vision_llm hot-swaps
        # it later via _apply_vision_provider.
        self.desktop = DesktopAutomationController(
            runner=LocalDesktopRunner(
                # The brain's multimodal provider (an Ollama vision model when
                # wired, the Echo fallback otherwise) feeds vision-guided
                # element location inside the runner that performs clicks.
                vision_provider=self.brain.completion_provider,
            ),
        )
        self.phone = PhoneControlController()
        self.browser = BrowserAutomationController(runner=PlaywrightBrowserRunner())
        # Vision-guided control + the shared bug log (data/bugs.json survives
        # restarts; the Vision panel and /bugs endpoints read the same file).
        self.bug_log = BugLog(self.data_dir / "bugs.json")
        self.vision = VisionController(
            self.desktop, bug_log=self.bug_log,
            llm_provider=self.brain.completion_provider,
        )
        # A dedicated vision model (configured in the Vision panel) overrides
        # the shared chat provider for element location — a user running a
        # small text chat model can still wire llava for vision. Restored from
        # the persisted config at the end of __init__ (_restore_vision_provider).
        self._vision_provider: object | None = None
        # ── Phase 7: the model manager ─────────────────────────────────────
        # ONE place answers "which model should serve this, and is there room
        # for it?". It is built BEFORE the vision pipeline on purpose: the
        # vision provider below asks it which model declares VISION, so the
        # manager is on the request path rather than beside it.
        #
        # Its provider is the SAME ``OllamaBackend`` the lifecycle layer drives
        # (``intelligence/model_manager.py``), imported rather than re-written:
        # a second implementation of "list/load/unload/size" would be a second
        # set of bugs. No ``lifecycle`` is passed because the manager's own load
        # already performs the eviction the lifecycle would — in the order the
        # specification asks for, with the protection the lifecycle lacks: a
        # model an ACTIVE task is using is refused, never unloaded underneath it.
        # ── Phase 14: governance, cost estimation, benchmarks, diagnostics ───
        # (The privacy policy itself is built earlier, above, before the brain
        # and Explore — both are handed it at construction.)
        #
        # The machine is measured once per process: the model manager's monitor
        # IS the governor's monitor, so a load decision and a resource report
        # cannot disagree about how much memory was free.
        self.hardware_monitor = HardwareMonitor()
        self.governor = ResourceGovernor(
            self.hardware_monitor,
            thresholds=GovernorThresholds(
                tight_free_ram_mb=self.config.resources.tight_free_ram_mb,
                critical_free_ram_mb=self.config.resources.critical_free_ram_mb,
                max_cpu_percent=self.config.resources.max_cpu_percent,
                max_gpu_utilization=self.config.resources.max_gpu_utilization,
                max_temperature_c=self.config.resources.max_temperature_c,
                min_battery_percent=self.config.resources.min_battery_percent,
            ),
        )
        # 14.6: an ESTIMATE per request, used by routing as a preference and
        # never as a gate. It rides on the decision's own metadata, which the
        # audit trail already stores, so the expected cost of a request is
        # visible afterwards without a second record of it.
        self.cost_estimator = TaskCostEstimator()
        # 14.1: measurements, stored where this build's other runtime state
        # lives. The reading callback samples the SAME monitor the governor
        # uses — a benchmark's RAM figure and a load decision's free-memory
        # figure are readings of one machine, not two.
        self.benchmark = ModelBenchmarking(
            store=JsonlBenchmarkStore(self.data_dir / "benchmarks.jsonl"),
            cap=self.config.resources.benchmark_cap,
            reading=self._benchmark_reading,
        )
        # 14.7: the component roster is registered at the end of __init__,
        # when every service it reports on actually exists.
        self.diagnostics = DiagnosticManager(
            timeout_seconds=self.config.resources.diagnostics_timeout_seconds
        )

        model_config = self.config.models
        self.model_manager = ModelManager(
            OllamaBackend(),
            registry=ModelRegistry(
                [
                    ModelProfile.from_mapping(declaration)
                    for declaration in model_config.declarations
                    if str(declaration.get("name", "")).strip()
                ]
            ),
            keep_alive=KeepAliveSettings.from_mapping(model_config.keep_alive_settings()),
            headroom_bytes=model_config.headroom_bytes,
            # 14.4/14.5: the governor is consulted on every load, and the
            # concurrent-resident limit is configuration rather than a constant
            # in the loader.
            monitor=self.hardware_monitor,
            advisor=self.governor,
            max_resident_models=self.config.resources.max_resident_models,
        )
        # ── Phase 33: adaptive model and compute intelligence ─────────────
        # ONE router over the SAME manager, profiles, monitor, benchmark and
        # Phase 27 learning engine. It adds selection/fallback/learning; it
        # does not discover models, probe hardware or load weights itself.
        # Only ACTUALLY configured endpoints are registered at boot (the live
        # local brain model and the live cloud model) — a declaration is not an
        # installed model, and a catalogue that lists phantom installs is worse
        # than one with nothing in it.
        self.model_router = AdaptiveModelRouter(
            self.model_manager,
            benchmark=self.benchmark,
            monitor=self.hardware_monitor,
            learning=self.continual,
            preferences=RoutingPreferences(
                allow_cloud=self.brain.cloud_allowed,
                max_concurrency=max(1, int(self.config.resources.max_resident_models) or 2),
            ),
            store=self.state_store,
            adapter_resolver=self._router_adapter,
            include_declared=False,
        )
        self._router_cloud_provider_id = ""
        self._router_cloud_model = ""
        self._router_catalog_refreshed_at = 0.0
        self._sync_model_router()
        # ── Phase 6: the vision pipeline ─────────────────────────────────
        # ONE manager owns "what is in this image?": OCR first (cheap and
        # deterministic), the model only when the text cannot answer it, and a
        # structured result either way. Its provider is resolved from
        # configuration, which is what makes the VLM a plug rather than a
        # dependency — see vision/providers.py and configs' `vision` section.
        self.vision_manager = VisionManager(
            provider=self._vision_pipeline_provider(),
            prefer_ocr=self.config.vision.prefer_ocr,
        )
        # The last structured result, kept so a follow-up ("now summarise it",
        # "click that button") plans against what was SEEN rather than against
        # the prose a person read. This is the "structured vision result ->
        # planner" hand-off: one bounded object, replaced each time.
        self._last_vision_result: VisionResult | None = None
        # ── Phase 21: real-time perception and abstraction ────────────────
        # The manager above answers "what is in this image"; this engine is what
        # makes that answer reusable over TIME — frames with identity, a fast
        # OCR/classical pass that always runs before any model, spatial
        # relationships with their arithmetic, tracking, observed temporal
        # change, and one structured scene with its confidence. It is built ON
        # the vision layer rather than beside it: a deep question is handed to
        # the SAME manager, the SAME OCR chain reads text, and a screen frame
        # arrives through the SAME approval-gated capture the Vision panel
        # uses. The expensive path is admitted through the SAME governor that
        # guards every other model load, so a machine with nothing to spare is
        # refused rather than surprised. Nothing here loads, downloads or
        # trains anything; it OBSERVES.
        self.perception = PerceptionEngine(
            vision=self.vision_manager,
            gate=PerceptionResourceGate(
                governor=self.governor,
                monitor=self.hardware_monitor,
                model_manager=self.model_manager,
                profile=self.config.perception.profile,
            ),
            observer=self._perception_event,
            profile=self.config.perception.profile,
            max_objects=self.config.perception.max_objects,
            screen_source=ScreenFrameSource(capture=self._perception_screen_capture),
            # No camera backend ships with this build, and the source says so
            # rather than failing somewhere deeper: a camera request ends as
            # UNAVAILABLE naming the missing provider.
            camera_source=CameraFrameSource(),
        )
        # THE Global Intelligence Layer — the single language brain every
        # entry point consumes before any subsystem sees raw text. It shares
        # the brain's LLM provider (semantic fallback only when deterministic
        # layers cannot parse) and keeps its own rolling interaction context.
        self.intelligence = GlobalInputIntelligence(
            completion_provider=self.brain.completion_provider,
        )
        # The perception capabilities are declared on the ONE registry the
        # orchestrator plans from, with availability probed live from the
        # engine — so "this machine has no vision model" is the same fact in
        # the capability table, the status surface and a planned step.
        register_perception_capabilities(self.intelligence.capabilities, self.perception)
        # ── Phase 22: world model, memory and state reasoning ──────────────
        # The perception engine above answers "what is in this frame". This
        # engine is what makes that answer REMEMBERED: observations reconciled
        # into entity identities, durable relationships, versions with their
        # transitions, a bounded history, bounded queries and deterministic
        # reasoning. It is built ON the layers before it — Phase 21's scenes are
        # its input, Phase 21's spatial arithmetic decides its relations, the
        # SAME JsonStateStore persists it, and the SAME capability registry and
        # resource governor are what it declares and asks. Nothing here loads,
        # downloads or trains anything, and nothing here decides to act.
        self.world = self._build_world_model()

        # The world capabilities are declared on the ONE registry the
        # orchestrator plans from, with availability probed live — so "no world
        # store is configured" and "no predictive model is wired" are the same
        # facts in the capability table, the status surface and a planned step.
        register_world_capabilities(self.intelligence.capabilities, self.world)
        # ── Decision engine (Phase 3) ────────────────────────────────
        # Between understanding and execution: which machinery does this request
        # deserve — a deterministic capability, a subsystem handler, the planner,
        # the agentic loop, the vision pipeline, the local model or the cloud —
        # and what does it therefore need. It executes NOTHING; the approval
        # layer is untouched. Local by default, and an external provider is only
        # ever an advisor (see decision/providers.py).
        decision_config = self.config.decision
        # Phase 5: ONE selector, shared by the decision layer and the planning
        # path, so "which tool would carry this out" has a single answer wherever
        # it is asked. It reads the same catalog the understanding layer plans
        # from, plus the live tool registry, and names a tool but never runs one.
        self.tool_selector = ToolSelector(
            catalog=self.intelligence.catalog,
            capabilities=self.intelligence.capabilities,
            # Live, not a snapshot: tools registered after boot (a plugin, a
            # restored artifact) must be selectable without a restart.
            registered=lambda: tuple(entry.tool.name for entry in self.tools.list()),
            # Phase 9.1: one observer on the ONE selector, so "tool.selected"
            # is announced for the decision path and the planning path alike.
            observer=self._tool_selected,
        )
        # ── Phase 5: tool metadata, discovery and the execution pipeline ─────
        # ONE catalogue describes every tool this build knows about — declared
        # entries, plus what the intent catalogue, the capability registry and
        # the runtime registry each contribute — and ONE retriever ranks it
        # against a request. The planner and the model escalation are given the
        # few tools that FIT the request rather than all of them: a list of
        # seventeen names is not a choice, it is a lottery.
        self._register_read_only_tools()
        # ── Phase 11: local knowledge and project awareness ──────────────────
        # ONE engine owns everything this installation reads off disk, and the
        # pipeline the phase names is its shape: ingest → chunk → index →
        # retrieve → rerank → budget. It is local-first and needs NO embedding
        # model — the dependency-free hashing embedder is the default and a real
        # model is supplied per batch and released again — so a machine with no
        # model at all still answers, lexically. Its tools are registered HERE,
        # before the catalogue is built, so the retriever can offer them exactly
        # like a built-in one. Nothing is read at boot.
        self._last_test_run = ""
        self.knowledge_engine = KnowledgeManager.from_dict(
            (self.state_store.read("knowledge_index") if self.state_store is not None else {}) or {},
            detector=ProjectDetector(
                bug_log=self.bug_log,
                # Read, never invented: see _test_status_hint.
                test_status_provider=self._test_status_hint,
            ),
        )
        for knowledge_tool in knowledge_tools(self.knowledge_engine):
            self.tools.register(knowledge_tool)
        self.tool_catalog = build_tool_catalog(
            intents=self.intelligence.catalog,
            capabilities=self.intelligence.capabilities,
            registry=self.tools,
        )
        self.tool_retriever = ToolRetriever(self.tool_catalog)
        self.tool_cache = ToolResultCache()
        # Phase 8.5: ONE risk/permission layer, reading the same catalogue the
        # executor already gates on. The executor asks it what an action IS, so
        # a tool that declares no permission scopes but is destructive or
        # external is still put to a person instead of running unannounced.
        self.risk = PermissionManager(catalog=self.tool_catalog)
        # ── NovaForge NF-01: the gaming workspace and session foundation ────
        # Built HERE, after the permission layer exists, because a session is a
        # consequential desktop action: it is declared (not inferred from its
        # name), assessed before it starts, and its decision is stored in the
        # session record. It composes the SAME desktop runner and state store as
        # every other feature — it is a subsystem, not a second brain — and its
        # frame loop only OBSERVES: NF-01 attaches no decision or input pipeline.
        self.risk.declare(
            "novaforge.session",
            risk_level=RiskLevel.MEDIUM,
            required_permission=PermissionScope.ENVIRONMENT_CONTROL,
            requires_confirmation=False,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        # The runner is typed as the desktop COMMAND protocol, which a test
        # double may satisfy without the capture/geometry seams. Resolve them
        # structurally and fall back to honest "unavailable" answers rather than
        # failing construction — a machine where capture cannot run should show
        # that in the workspace, not refuse to start the application.
        desktop_runner = self.desktop.runner
        novaforge_capture = getattr(desktop_runner, "capture_screen", None)
        # The window-surface seam: PrintWindow can see a covered window, which a
        # desktop crop cannot. Wiring it gives NovaForge a capture ROUTER (it
        # picks a backend by declared capability and validates the pixels);
        # without it the manager keeps the single desktop-crop path.
        window_capture = getattr(desktop_runner, "capture_window", None)
        # Declared before the branch so ``None`` is a legal value of this name: a
        # runner without the seam must leave the manager's window backend
        # UNWIRED (it reports the capability as unavailable), never wired to a
        # stub that would claim it.
        novaforge_capture_window: Callable[[int, str], Awaitable[Any]] | None = None
        if window_capture is not None:
            # Ask for the 48x27 paint side car with every frame: the router then
            # judges the pixels from 3888 bytes instead of decoding a 5.2 MP PNG
            # per frame, and PrintWindow's side car covers exactly the window's
            # region, so it is the frame's own paint. The seam's call shape stays
            # ``(handle, path)`` for every backend that drives it.
            async def novaforge_capture_window(handle: int, path: str) -> Any:
                return await window_capture(handle, path, thumbnail=True)

        novaforge_geometry = getattr(desktop_runner, "window_geometry", None)
        novaforge_windows = getattr(desktop_runner, "window_lines", None)
        # Remediation R1/R2: the gameplay injector and the verifier's evidence
        # probe, both built from the SAME DPI-aware worker that captures frames.
        # NovaForge gets its own ActionRunner (and therefore its own InputGuard)
        # so a game session's held keys can never be cleared by — or clear — a
        # JARVIS workflow's presses. A host without a worker leaves both None,
        # and the session then reports no input path instead of claiming one.
        novaforge_input = None
        novaforge_probe = None
        input_worker_factory = getattr(desktop_runner, "input_worker", None)
        handle_probe = getattr(desktop_runner, "window_by_handle", None)
        if callable(input_worker_factory) and callable(handle_probe) and capture_supported_here():
            try:
                novaforge_input = ScreenInput(send=input_worker_factory().send_input)
                novaforge_probe = handle_probe
            except Exception:  # noqa: BLE001 - an unwired worker is a capability gap
                novaforge_input = None
                novaforge_probe = None
        # A objective may name a game-written state artifact, and the only paths
        # it may name are these roots. The operator can point this at the folder
        # their game writes saves/logs into; without a declaration the verifier
        # reports itself unready rather than reading an unapproved path.
        artifact_roots: list[Path] = []
        declared_roots = os.environ.get("NOVACONTROL_NOVAFORGE_ARTIFACT_ROOTS", "")
        for part in declared_roots.split(os.pathsep):
            text = part.strip()
            if text:
                artifact_roots.append(Path(text).expanduser())
        if not artifact_roots:
            artifact_roots.append(self.data_dir / "novaforge" / "artifacts")
            artifact_roots.append(Path(tempfile.gettempdir()))
        # NF-11: game discovery and the launch lifecycle. It reuses the JARVIS
        # desktop runner for every platform fact (Steam manifests, Start Menu
        # index, process identity, memory, launch and graceful close) and adds
        # only the catalog and the ownership rules. A runner that cannot supply
        # a seam leaves the service unbuilt rather than half-wired.
        self.games = self._build_game_service(desktop_runner)
        self.novaforge = NovaForgeManager(
            data_dir=self.data_dir,
            # NF-18: game knowledge uses the SAME memory store as every other
            # durable memory, so there is one persistence path, not a second DB.
            memory=self.memory,
            capture=novaforge_capture or self._novaforge_no_capture,
            geometry=novaforge_geometry or self._novaforge_no_geometry,
            window_lines=novaforge_windows or self._novaforge_no_windows,
            capture_window=novaforge_capture_window,
            release_inputs=getattr(desktop_runner, "release_all_inputs", None),
            action_input=novaforge_input,
            objective_probe=novaforge_probe,
            # NF-08 B: the OCR objective reads through the SAME Windows engine
            # the vision-guided click uses. On a host without it the verifier
            # is not installed at all, and the capability says so.
            ocr_reader=(
                self._perception_screen_text if sys.platform.startswith("win") else None
            ),
            artifact_roots=tuple(artifact_roots),
            permissions=self.risk,
            publish=self._novaforge_publish,
            game_launcher=self.games,
            # NF-15: the launch path's own process-identity probe, so an
            # observation can tell an exited process from a destroyed window
            # (a reused pid is a different process). Absent on a test double or
            # a non-Windows host, where the observer reports "unknown" instead
            # of guessing.
            process_identity=getattr(desktop_runner, "process_identity", None),
            # NF-22: the autonomous run's admission gate reads the SAME governor
            # (and therefore the same monitor) every other load decision in this
            # build asks, so a run cannot be admitted into a machine the rest of
            # the build has already classed as under pressure.
            autonomy_resources=self._novaforge_autonomy_resources,
            capture_supported=bool(
                capture_supported_here() and novaforge_capture is not None and novaforge_geometry is not None
            ),
        )
        # NF-08 A/C: observation and the closed loop. The builder is built PER
        # RUN from whatever manager is installed, because it reads that
        # manager's own window probe and capture seam — a builder bound at boot
        # would keep reading a manager that has since been replaced. The loop
        # acts only through the manager's plan/execute gates, so the Guardian,
        # digest binding and action budget are not bypassed by being
        # "automatic". The policy is an explicit navigation rule, not a
        # gameplay brain, and its capability says exactly that.
        self._novaforge_loops: dict[str, asyncio.Event] = {}
        # NF-10: every finished loop run becomes one comparable trial row. It is
        # PROCESS-local on purpose — the durable record is the acceptance
        # script's JSON artifact, and a panel must not imply it survives a
        # restart when it does not.
        self._novaforge_trials: list[PolicyTrial] = []
        self._novaforge_trial_count = 0
        # NF-09: ONE describer for the process, resolving the vision provider at
        # CALL time so a model installed (or removed) at runtime is what gets
        # used, without rebuilding the observation path or restarting.
        self._novaforge_describer: VisionDescriber | None = None
        self.novaforge.decision_capability = self._novaforge_loop_capability
        # NF-04 composes the session manager: it starts ONE real observation
        # session per run and reads that session's own telemetry, timeline and
        # record. It gets the same store and event seam, so benchmark history is
        # persisted and observable without a second store or bus.
        self.novaforge_benchmarks = NovaForgeBenchmarkLab(
            manager=self.novaforge,
            publish=self._novaforge_publish,
        )
        # NF-05 has no runner of its own: an evaluation is a game/scenario/baseline
        # record around one NF-04 benchmark run. It gets the same store and event
        # seam, so an evaluation can never start a second session or timeline.
        self.novaforge_evaluations = NovaForgeEvaluationLab(
            benchmark=self.novaforge_benchmarks,
            publish=self._novaforge_publish,
        )
        # NF-06 Forge Coach: a READ-ONLY analyst over the records NF-01…NF-05
        # already own. It persists one thing — a recommendation's status, because
        # that is the operator's decision and must survive a restart — and it
        # recomputes every finding from the evidence on each read, so a diagnosis
        # can never outlive the records it describes.
        self.novaforge_coach = NovaForgeCoach(
            manager=self.novaforge,
            benchmark=self.novaforge_benchmarks,
            evaluations=self.novaforge_evaluations,
            publish=self._novaforge_publish,
        )
        # NF-06 experiments SEQUENCE two NF-05 evaluations; they are not a third
        # runner. The permission gate is the SAME risk layer the tool executor
        # uses, asked with an explicit read verb so a category id cannot be
        # verb-derived into a refusal.
        self.novaforge_experiments = NovaForgeExperimentLab(
            evaluations=self.novaforge_evaluations,
            publish=self._novaforge_publish,
            permission=self._novaforge_experiment_permission,
        )
        self.tool_executor = ToolExecutor(
            self.tools,
            catalog=self.tool_catalog,
            cache=self.tool_cache,
            normalizer=OutputNormalizer(),
            risk=self.risk,
            events=self._tool_event,
        )
        # ── Phase 23: interactive learning and exploration ────────────────
        # Built HERE, after the risk/permission layer exists, because that layer is
        # what stands in front of a real action: the safety gate is handed the SAME
        # ``self.risk`` the tool executor gates on, so "may this experiment act?" is
        # decided by the layer that already decides what may run rather than by a
        # bespoke check that could drift from it. The manager proposes candidate
        # explanations only from a space an environment declares, makes an
        # expectation only when a rule justifies one, checks every ceiling BEFORE an
        # action, and keeps a learned rule scoped, versioned and reversible. Its
        # events go on the SAME bus, its objectives into the SAME state store, and
        # its capabilities on the SAME registry.
        self.learning = self._build_interactive_learning()
        register_learning_capabilities(self.intelligence.capabilities, self.learning)
        # ── Phase 24: planning, reasoning and action policy ────────────────
        # Built HERE, after the world model, the permission layer and the
        # learning manager all exist, because it is composed FROM them: grounding
        # reads Phase 22's state, the estimator may cite a Phase 23 learned rule,
        # and the action policy asks the SAME ``self.risk`` the tool executor
        # gates on. Execution runs through the application's own
        # ``self.workflow_executor`` with a fresh-state gate in front of it, so a
        # planned step is re-checked immediately before it runs and refused
        # (DENIED, never retried) when the state no longer supports it. Its events
        # go on the SAME bus, its goals into the SAME state store, and its
        # capabilities on the SAME registry.
        self.goals = self._build_goal_planning()
        register_planning_capabilities(self.intelligence.capabilities, self.goals)
        # ── Phase 13: scheduled automations and the operational audit trail ──
        # The engine stores requests plus schedules and executes NOTHING itself:
        # its runner is this application's request path (see
        # ``_run_automation_task``), so a scheduled task travels the same intent →
        # decision → plan → permission → execution path a spoken one does. It is
        # given the SAME risk layer the tool executor gates on, and
        # ``automation.run`` is declared HIGH beside the code that carries runs
        # out — so an unapproved task is refused by the layer that already decides
        # what may run, rather than by a bespoke check that could drift from it.
        self.risk.declare(
            AUTOMATION_RUN_SCOPE,
            risk_level=RiskLevel.HIGH,
            requires_confirmation=True,
            reversible=True,
            external_side_effect=False,
        )
        # The audit trail is local by construction: a JSONL file inside this
        # application's data directory, redacted on the way in, bounded by the
        # operator's retention settings.
        self.audit = AuditLogger(
            sink=JsonlAuditSink(self.data_dir / AUDIT_DIRECTORY / AUDIT_FILENAME),
            retention=self._audit_retention(),
        )
        # ── Phase 25: embodied sessions and their ONE input door ─────────────
        # Built here rather than beside the goal planner because it needs the
        # audit trail that was just constructed: every environment input is a
        # consequential action and is recorded on the SAME trail as a desktop or
        # browser command. The permission declaration is registered beside the
        # code that sends the input, so "what may drive an environment" has one
        # answer — and it is explicit rather than derived from the name, because
        # a verb-derived reading of "environment_input" is a guess about a
        # grant.
        self.risk.declare(
            ENVIRONMENT_INPUT,
            risk_level=RiskLevel.LOW,
            required_permission=PermissionScope.ENVIRONMENT_CONTROL,
            requires_confirmation=False,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        self.embodied = self._build_embodied()
        register_embodied_capabilities(self.intelligence.capabilities, self.embodied)
        # ── Phase 26: the generalization benchmark ────────────────────────────
        # Built last of the measurement layers because it only READS: it takes
        # the corpus, runs a bounded solver over it and stores its own runs. The
        # capability rows are registered beside it for the same reason the
        # embodied ones are — a capability that is declared away from the code
        # that proves it drifts into claiming things this build does not do.
        self.generalization = self._build_generalization()
        register_generalization_capabilities(self.intelligence.capabilities, self.generalization)
        self.automation_engine = AutomationEngine.from_dict(
            (
                self.state_store.read("automation_tasks")
                if self.state_store is not None
                else {}
            )
            or {},
            permissions=self.risk,
            evaluate_condition=self._evaluate_automation_condition,
            publish=self._automation_event,
            max_failures=self.config.automation.max_failures,
        )
        # The ticker is started by start() and stopped by stop(); None until then,
        # so a machine that never started the background loop never runs scheduled
        # work, and nothing is left running after a stop.
        self._automation_ticker: asyncio.Task[None] | None = None
        self._automation_ticks = 0
        self._product_autonomy_ticker: asyncio.Task[None] | None = None
        # ── Phase 30: persistent objectives and personal operations ─────────
        # The service composes the layers above rather than replacing them: it
        # schedules nothing itself (the ticker below calls it), executes nothing
        # itself (its executor is this application's request path), and decides
        # authority nowhere else (the SAME ``self.risk`` the tool executor gates
        # on). The default task scope is declared beside the code that carries a
        # task out, so a task cannot run under an undeclared grant.
        self.risk.declare(
            DEFAULT_TASK_SCOPE,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        self.operations = OperationsService.from_dict(
            (
                self.state_store.read("operations")
                if self.state_store is not None
                else {}
            )
            or {},
            permissions=self.risk,
            enabled=bool(self.config.automation.enabled),
        )
        self.operations.subscribe(
            execute_task=self._execute_operation_task,
            reassess_task=self._reassess_operation_task,
            # Policy B (operator-approved 2026-12-04): an objective task whose
            # `agent` is "pipeline:<goal>" runs the Phase 28 collaboration engine
            # instead of the single-agent request path. The service still owns
            # the lifecycle, the permission layer and the approval gate; this is
            # only the run.
            run_pipeline=self._run_operation_pipeline,
            publish=self._operations_event,
            persist=self.persist,
        )
        self._operations_ticker: asyncio.Task[None] | None = None
        self._operations_ticks = 0
        # ── Phase 31: transferable, general-purpose skills ─────────────────
        # One service over ONE catalog, persisted through the SAME store and
        # announced on the SAME bus. It owns no execution engine: every step is
        # handed to ``_execute_skill_step`` below, which routes through the
        # application's existing request, tool, desktop and browser paths. The
        # scope a skill step runs under is declared here, beside the code that
        # carries it out, exactly like the Phase 30 task scope above.
        self.risk.declare(
            DEFAULT_SKILL_SCOPE,
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        self.skill_service = SkillService.from_dict(
            (
                self.state_store.read("skills")
                if self.state_store is not None
                else {}
            )
            or {},
            permissions=self.risk,
            learning=self.continual,
            environment=(
                "windows"
                if sys.platform.startswith("win")
                else "darwin"
                if sys.platform == "darwin"
                else "linux"
            ),
            available_tools=lambda: tuple(
                entry.tool.name for entry in self.tools.list()
            ),
            execute_step=self._execute_skill_step,
            persist=self.persist,
            publish=self._skills_event,
        )
        # ── Phase 15: trajectories, evaluation and reward ──────────────────
        # An OBSERVER of the lifecycle this file already publishes, not another
        # execution path: the recorder subscribes to the SAME event bus a few
        # lines up (attached by EvaluationModule's start), groups what it hears
        # by the correlation id the request path already threads, and hands the
        # finished row to the service, which filters, scores, rewards and stores
        # it. Nothing here can fail a request: the recorder's handler and the
        # service's sink both swallow their own errors.
        self.evaluation = self._build_evaluation_service()
        # ── Phase 16: supervised fine-tuning ───────────────────────────────
        # Built from the SAME Phase 15 service above (a dataset is built from
        # what really happened, not from a second capture) and from the SAME
        # model and resource layers the request path uses (an estimate is
        # about THIS machine). Nothing here trains: the default configuration
        # is dry_run, the training libraries are optional, and a real run has
        # to be asked for explicitly.
        self.training = self._build_training_manager()
        # ── Phase 17: preference optimization (DPO / ORPO) ──────────────────
        # Built on the SAME stores, the SAME model registry and the SAME Phase
        # 15 service the training manager above uses: a preference run is a run,
        # a preference model is a registered model, and a second registry or
        # run store would be a second thing to keep honest. Only the pair
        # datasets and the review queue are new files.
        self.preference = self._build_preference_manager()
        # ── Phase 18: RLHF / RLAIF ──────────────────────────────────────────
        # Built on the SAME stores, the SAME registry and the SAME checkpoint
        # management as the two training managers above: an RL run is a run, an
        # RL candidate is a registered model, and a second run store or registry
        # would be a second thing to keep honest. What is new is feedback,
        # evaluator ratings, reward datasets and disagreement records — four
        # JSONL files in the same folder. Nothing here starts training, and the
        # default configuration is a dry run.
        self.rlhf = self._build_rlhf_manager()
        # ── Phase 19: RLVR + critique-based learning ────────────────────────
        # Optional and experimental by construction: three stores of its own
        # (critiques, corrections, critique dataset versions) and a verifier
        # registry, built on the SAME run store, model registry, checkpoint
        # management and event bus. Nothing here starts training, no model is
        # loaded to answer a question, and the default configuration is a dry
        # run with deterministic-only verification.
        self.rlvr = self._build_rlvr_manager()
        # Phase 9.2/9.3: the capability registry is the ONE place that answers
        # what this installation can do. It is the registry the intelligence
        # layer already maintains — attached to the catalogues rather than
        # restated — plus the tools from the catalogue (projected) and the plan
        # actions this application can actually carry out, declared below.
        self.capabilities: CapabilityRegistry = self.intelligence.capabilities
        # Attached, not fed: the registry projects the tools the catalogue says
        # are really here at QUERY time, so a tool that becomes runnable later
        # needs no re-registration, and there is no second copy of the tool set
        # that could disagree with the catalogue.
        self.capabilities.attach(
            catalog=self.intelligence.catalog,
            tools=self.tool_catalog,
            tool_names=lambda: tuple(entry.tool.name for entry in self.tools.list()),
            model_probe=self._model_available,
        )
        self._declare_actions()
        # Phase 10: the plugin SDK runs third-party functionality against the
        # SAME registries the core uses — tools, the catalogue, the capability
        # registry — and the same risk layer, so a plugin's tool is gated and
        # found exactly like a built-in one, and withdrawn the same way when
        # its plugin is disabled or unloaded. Nothing is loaded here: what to
        # run is a decision, not a boot step.
        self.plugins = PluginManager(
            tools=self.tools,
            catalog=self.tool_catalog,
            capabilities=self.capabilities,
            permissions=self.risk,
            event_bus=self.event_bus,
        )
        # Phase 14.3: a configured REMOTE decision provider is the
        # allow_remote_model control's business. Wrapping it here is what makes
        # that control real — while the policy keeps remote models closed the
        # engine sees a switched-off provider and answers locally, and a mode
        # change takes effect on the next request with no re-wiring.
        decision_provider: DecisionProvider | None = build_decision_provider(
            decision_config.provider,
            endpoint=decision_config.jev_endpoint,
            timeout_s=decision_config.jev_timeout_s,
            allow_remote=decision_config.allow_remote,
        )
        if decision_provider is not None:
            decision_provider = PrivacyGatedDecisionProvider(
                decision_provider,
                enabled=lambda: self.privacy.allows(PrivacyAction.REMOTE_MODEL),
            )
        self.decision = DecisionEngine(
            capabilities=self.intelligence.capabilities,
            provider=decision_provider,
            requested_provider=decision_config.provider,
            selector=self.tool_selector,
        )
        # The agent loop drives the phases in order and cannot skip the last
        # two: results are verified, and anything unverified travels into the
        # final response instead of being rounded up to success. It has no
        # opinion about tools or models — every phase is one of this
        # application's own methods.
        self.agent_loop = AgentLoop(
            understand=self.intelligence.understand_async,
            decide=self._decide_for_agent,
            plan=self._plan_for_agent,
            execute=self.workflow_executor.execute,
            escalate=self._escalate_plan_run,
            max_cycles=self.config.planning.max_cycles,
        )

        # ── Agentic architecture (agentcore) ─────────────────────────
        # The orchestrator composes the controllers above; it owns task state,
        # planning, perception, verification, recovery, application knowledge,
        # and the evaluation ledger. Vision gets the REAL completion provider
        # (falling back internally when no multimodal model is available).
        self._agentic_knowledge = ApplicationKnowledgeGraph(
            self.state_store.read("agentic_knowledge") if self.state_store is not None else None
        )
        self._agentic_evaluation = EvaluationLedger()
        self._agentic_evaluation.load(self.state_store.read("agentic_evaluation") if self.state_store is not None else {})
        self._agentic_persist()
        self.agentic = AgenticOrchestrator(
            perception=UiPerceptionEngine(
                vision_processor=self._build_vision_processor(),
                browser_runner=self.browser.runner,
                completion_provider=self.brain.completion_provider,
                # The three seams that make an agentic observation REAL: the
                # window probe (the OS's own list of visible windows), the
                # approval-gated screen capture, and the OCR reader that turns a
                # frame into text. Wiring none of them is what the game-control
                # audit measured — a loop that observed nothing, six times per
                # run, while reporting honestly that it could not verify.
                window_probe=self._perception_window_probe,
                window_details_probe=self._perception_window_details,
                screenshot_provider=self._perception_screen_capture,
                screen_text_reader=self._perception_screen_text,
                display_probe=probe_displays,
            ),
            actions=ActionEngine(
                browser_runner=self.browser.runner,
                browser_controller=self.browser,
                desktop_runner=self.desktop.runner,
                desktop_controller=self.desktop,
            ),
            planner=AdaptivePlanner(),
            verifier=Verifier(),
            recovery=RecoveryEngine(knowledge=self._agentic_knowledge),
            knowledge=self._agentic_knowledge,
            evaluation=self._agentic_evaluation,
            interpreter=TaskInterpreter(completion_provider=self.brain.completion_provider),
            research_fn=self._agentic_research,
            persist_fn=self._agentic_persist,
            event_bus=self.event_bus,
        )
        self.computer = ComputerOperator(
            orchestrator=self.agentic,
            perception=self.agentic.perception,
            history=ComputerOperationHistory(self.state_store),
            devices=DeviceRegistry(
                desktop_runner=self.desktop.runner,
                browser_runner=self.browser.runner,
                phone_status=self.phone.status,
            ),
            permissions=self.risk,
            interpreter=self.agentic.interpreter,
            planner=self.agentic.planner,
            desktop_runner=self.desktop.runner,
            desktop_controller=self.desktop,
            browser_controller=self.browser,
        )

        # ── Specialized agents (Phase 12) ────────────────────────────
        # Built ON the orchestration above, not beside it: one shared
        # SpecialistPipeline walks all eight stages (NLU → Context → Decision
        # → Planner → Tool Selection → Execution → Verification → Recovery)
        # using the interpreter, the Phase 11 knowledge engine, the Phase 8
        # risk layer and the live tool registry this build already has. Both
        # specialists register in the SAME AgentRegistry the coordinator and
        # the agent event bus dispatch through, and they are registered
        # `prefer=True` so a coding request reaches the real developer agent
        # instead of its deterministic placeholder — which stays registered,
        # because a build with no workspace still needs an answer.
        self._specialist_pipeline = self._build_specialist_pipeline()
        self.developer_agent = DeveloperAgent(
            root=Path.cwd(),
            engine=self.self_improvement,
            pipeline=self._specialist_pipeline,
            change_builder=build_auto_code_changes,
            bug_log=self.bug_log,
        )
        self.research_agent = ResearchAgent(
            provider=self.explore,
            pipeline=self._specialist_pipeline,
        )
        self.data_analysis_agent = DataAnalysisAgent(
            root=Path.cwd(), pipeline=self._specialist_pipeline
        )
        self.verification_agent = VerificationAgent(
            root=Path.cwd(), pipeline=self._specialist_pipeline
        )
        for specialist in (
            self.developer_agent,
            self.research_agent,
            self.data_analysis_agent,
            self.verification_agent,
        ):
            self._install_specialist(specialist)
        # Phase 28: coordination sits ABOVE the registry. The engine hands each
        # subtask to one of the specialists above, so no second agent loop and
        # no second planner exists; it only schedules, shares declared context,
        # resolves conflicts and aggregates verified evidence.
        self.collaboration = self._build_collaboration()

        # Last boot step: re-apply any persisted vision model so element
        # location uses it immediately (no restart, no UI round-trip).
        self._restore_vision_provider()

        self.runtime.register_module(MemoryModule(self.memory))
        self.runtime.register_module(PlanningModule(self.planning, self.workflow_executor))
        self.runtime.register_module(AgentModule(self.agent_registry, self.coordinator))
        self.runtime.register_module(ToolModule(self.tool_executor))
        self.runtime.register_module(ExploreModule(self.explore))
        self.runtime.register_module(PluginMarketplaceModule())
        # Phase 11: knowledge on the bus — search, ingest, context and project
        # detection as requests, with a correlated reply, so a module (or a
        # plugin) can ask what this build knows without importing the engine.
        self.runtime.register_module(KnowledgeModule(self.knowledge_engine))
        self.runtime.register_module(DesktopAutomationModule(self.desktop))
        self.runtime.register_module(PhoneControlModule(self.phone))
        self.runtime.register_module(BrowserAutomationModule(self.browser))
        self.runtime.register_module(VisionModule())
        self.runtime.register_module(VoiceModule())
        # Phase 15: the evaluation module attaches the trajectory recorder to
        # the bus at start (and detaches it at stop, writing out any partial
        # capture instead of losing it), and answers the evaluation.* requests.
        self.runtime.register_module(EvaluationModule(self.evaluation))
        # Phase 16: the training surface answers status/dataset/run/model
        # questions on the bus. It deliberately exposes no start or cancel
        # path: a run is started by an operator through the CLI or the API,
        # never by another module that decided to "improve" something.
        self.runtime.register_module(TrainingModule(self.training))
        # Phase 17: the preference surface answers status/dataset/review/algorithm
        # questions on the bus. Review DECISIONS stay off it deliberately: a
        # reviewer's choice changes what a future dataset may train on and must
        # carry a name, which a bus message too easily does not.
        self.runtime.register_module(PreferenceModule(self.preference))
        # Phase 18: the RLHF/RLAIF surface answers status/feedback/ratings/
        # disagreement/dataset/algorithm/estimate/pipeline questions on the bus.
        # Decisions and ratings stay off it: settling a feedback row and rating
        # a candidate both change what a future dataset may train on, and both
        # must carry a name.
        self.runtime.register_module(RLHFModule(self.rlhf))
        # Phase 19: the RLVR surface answers status/verifier/critique/correction/
        # dataset/pipeline/dry-run questions on the bus. Recording a critique or
        # a correction stays off it, for Phase 18's reason: both change what a
        # future dataset may train on and both must carry a name.
        self.runtime.register_module(RLVRModule(self.rlvr))

        # Phase 14, last boot steps: point the ONE cloud switch at the policy,
        # and give the diagnostic roster the components it reports on (every
        # service above now exists).
        self._apply_execution_mode()
        self._register_diagnostics()
        # Phase 34: the components the Phase 14 roster did not yet name. They
        # report live observations from the same services; no process is started
        # just to answer a check.
        self._register_phase34_diagnostics()
        # Phase 15: point the recorder at the operator's current choice and
        # apply the configured retention once, at boot.
        self.apply_evaluation_settings()
        # Phase 16: and the same for the training defaults — the dry-run
        # switch, the checkpoint cap and this machine's usual parameters.
        self.apply_training_settings()
        # Phase 17: and for the preference defaults (objective, beta, dry-run,
        # checkpoint cap), so a deployment's opinion is in place before anyone
        # asks what a DPO run would cost.
        self.apply_preference_settings()
        # Phase 18: and for the RL defaults (mode, policy algorithm, reward
        # provider, dry-run, checkpoint cap), so a deployment's opinion is in
        # place before anyone asks what an RL run would cost or do.
        self.apply_rlhf_settings()
        # Phase 19: and for the RLVR defaults (verifier policy, reward policy,
        # critique policy, dry-run, checkpoint cap), so this deployment's idea
        # of what may count as evidence is in place before anything is verified.
        self.apply_rlvr_settings()
        # Phase 34: the ONE operational control plane over the diagnostic roster,
        # the audit trail, the permission layer and the durable state store. It
        # is constructed after every service it observes, and it adds no second
        # health registry or recovery runner.
        self.self_management = self._build_self_management()
        # Phase 35: business opportunity validation sits on the SAME Explore,
        # knowledge, state, event and audit seams as the rest of the platform.
        # It runs no external action of its own and cannot set a verdict without
        # the evidence rules in the service.
        self.business_opportunities = self._build_business_opportunities()
        # One advisory specialist in the EXISTING registry. The eight phase
        # responsibilities stay deterministic service modules; this agent only
        # reads and summarises recorded evidence through the same service.
        self.agent_registry.register(build_business_agent(self.business_opportunities))
        # Phase 36: validated Phase 35 opportunities become one durable product
        # project each. Tasks execute through the SAME AgentRegistry above; the
        # product agent is advisory and cannot approve or launch anything.
        self.product_pipeline = self._build_product_pipeline()
        self.agent_registry.register(build_product_agent(self.product_pipeline))
        self.runtime.register_module(ProductModule(self.product_pipeline))
        # Phase 37: customer acquisition, sales and support over launch-authorized
        # Phase 36 products. Outbound communication has no sender unless one is
        # injected explicitly; the default is an honest not_configured result.
        self.customer_growth = self._build_customer_growth()
        self.agent_registry.register(build_customer_agent(self.customer_growth))
        self.runtime.register_module(CustomerModule(self.customer_growth))
        # Phase 38: venture operations and financial intelligence over the
        # existing state, event, audit, memory and Phase 35/36/37 seams. It
        # records and analyses money; it cannot move it.
        self.business_finance = self._build_business_finance()
        self.agent_registry.register(build_finance_agent(self.business_finance))
        self.runtime.register_module(FinanceModule(self.business_finance))
        # Phase 39: portfolio registry and intelligence over the SAME Phase 35–38
        # services. It stores references, never a second ledger, and cannot move
        # funds, change a finalized entry or execute a strategic decision.
        self.portfolio_manager = self._build_portfolio_manager()
        self.agent_registry.register(build_portfolio_agent(self.portfolio_manager))
        self.runtime.register_module(PortfolioModule(self.portfolio_manager))
        self._self_management_ticker: asyncio.Task[Any] | None = None
        self._self_management_cycles = 0
        try:
            _self_management_interval = float(
                os.getenv("NOVACONTROL_SELF_MANAGEMENT_INTERVAL", "30")
            )
        except (TypeError, ValueError):
            _self_management_interval = 30.0
        # Monitoring is periodic, not a tight loop: a five-second floor keeps a
        # misconfigured environment from turning health probes into a hot loop.
        self._self_management_interval = max(
            5.0, min(_self_management_interval, 3600.0)
        )

    # --- Brain mode (local scratch ↔ local LLM) ---

    def _build_vision_processor(self) -> object:
        """Multimodal vision processor backed by the live LLM provider.

        The old registration `VisionModule()` silently used the deterministic
        fallback forever; the agentic perception engine needs the real thing,
        with graceful internal fallback when no multimodal model is present.
        """
        from novacontrol.vision.multimodal import MultimodalVisionProcessor

        return MultimodalVisionProcessor(llm_provider=self.brain.completion_provider)

    async def _agentic_research(self, question: str) -> dict[str, Any]:
        """Research bridge: agentcore asks, the existing Explore engine answers.

        Returns a flat dict (summary + sources) so agentcore stays decoupled
        from the explore package.
        """
        report = await self.explore.research(
            ExploreRequest(topic=question, depth="quick", max_sources=4, include_videos=False)
        )
        return {
            "summary": report.overview or report.answer or report.detailed_explanation[:500],
            "sources": [source.to_dict() for source in report.sources[:5]],
        }

    def _agentic_persist(self) -> None:
        """Persist agentic knowledge and evaluation state as JSON namespaces."""
        if self.state_store is None:
            return
        try:
            self.state_store.write("agentic_knowledge", self._agentic_knowledge.to_dict())
            self.state_store.write("agentic_evaluation", self._agentic_evaluation.snapshot())
        except Exception:
            pass  # persistence failures never break a running task

    async def run_agentic_task(self, request: str) -> dict[str, Any]:
        """Run the full agentic loop and capture its verified evidence.

        The orchestrator already records per-step verifier results and a final
        verdict. Those are the only fields used here: a bare action success is
        not a completed task, so an agentic run with no final verification stays
        partial/unverified in the learning corpus.
        """
        learning_started = time.perf_counter()
        state = await self.agentic.run_task(request)
        payload = state.to_dict()
        try:
            self._capture_agentic_learning(
                payload,
                elapsed_ms=(time.perf_counter() - learning_started) * 1000.0,
            )
        except Exception:
            pass
        return payload

    # --- Specialized agents (Phase 12) ---

    def _build_specialist_pipeline(self, *, authorize: bool = False) -> SpecialistPipeline:
        """The shared specialist stage runner, wired to this build's services.

        `authorize=True` is the per-RUN scope for a call the user explicitly
        approved (the same convention the improvement workflow uses): a fresh
        pipeline whose approval gateway says yes, rather than a flag flipped on
        the build's own pipeline, which every other caller shares.
        """
        # The interpreter runs heuristically, without the chat model: its
        # model-assisted mode only refines the subtask list, and neither
        # specialist reads that list (their decisions and plans come from their
        # own routing and the query frame). Wiring the model in would buy a
        # 10–40s round trip per run for a field nobody consumes.
        return SpecialistPipeline(
            interpreter=TaskInterpreter(),
            permissions=self.risk,
            approvals=ApprovedApprovalGateway() if authorize else DenyByDefaultApprovalGateway(),
            tools=self.tools,
            knowledge=self.knowledge_engine,
            event_bus=self.event_bus,
            # Phase 31 → Phase 28: a specialist that has no procedure of its
            # own now selects a validated skill from the ONE library instead of
            # reporting nothing to do. The library is the same one `/skills`
            # manages; this adds no second registry or executor.
            skills=_PipelineSkillProvider(self),
        )

    def _install_specialist(self, agent: RunnableAgent) -> None:
        """Register a specialist in place of the deterministic stub for its role.

        The stub is a placeholder, not a second opinion: leaving both registered
        would make "which agent answers a coding request?" depend on registration
        order, and the placeholder would keep winning for anyone enumerating the
        role. Stubs for roles nobody implements stay exactly where they are.
        """
        for existing in self.agent_registry.by_role(agent.role):
            if type(existing) is SpecializedAgent:
                self.agent_registry.unregister(existing.name)
        self.agent_registry.register(agent, prefer=True)

    async def developer_task(self, goal: str, *, authorize: bool = False) -> dict[str, Any]:
        """Run the Developer Agent: inspect, plan, and — only if authorized — write.

        Without `authorize` the run is read-only in practice: the risk layer
        refuses the write steps (they declare FILESYSTEM_WRITE at HIGH risk) and
        the report says which steps were refused. Nothing is written "because
        the agent asked".
        """
        agent = self.developer_agent
        if authorize:
            agent = agent.clone(self._build_specialist_pipeline(authorize=True))
        return (await agent.run_task(goal)).to_dict()

    async def research_task(self, question: str, *, allow_web: bool = True) -> dict[str, Any]:
        """Run the Research Agent: cited claims, evidence labelled apart.

        The privacy policy is asked ONCE, here: with external search closed (or
        the mode set to LOCAL_ONLY) the run degrades to local knowledge instead
        of failing, which is the local-first behaviour the mode promises rather
        than an error a user has to work around.
        """
        if allow_web and not self.privacy.allows(PrivacyAction.EXTERNAL_SEARCH):
            decision = self.privacy.evaluate(PrivacyAction.EXTERNAL_SEARCH)
            allow_web = False
            # Observability: a closed path is a recorded decision, not a
            # silently omitted search step.
            await self._announce(
                EventType.PRIVACY_DENIED.value,
                action=PrivacyAction.EXTERNAL_SEARCH.value,
                reason=decision.reason,
                control=decision.control,
                mode=decision.mode.value,
            )
        agent = self.research_agent
        if not allow_web:
            agent = ResearchAgent(
                provider=self.explore,
                pipeline=self.research_agent.pipeline,
                allow_web=False,
            )
        return (await agent.run_task(question)).to_dict()

    def specialist_agents(self) -> dict[str, Any]:
        """What this build's specialists are, and which stages they run through."""
        return {
            "stages": [stage.value for stage in STAGE_ORDER],
            "agents": [self.developer_agent.declares(), self.research_agent.declares()],
        }

    def agentic_metrics(self) -> dict[str, Any]:
        return self._agentic_evaluation.to_dict()

    def agentic_knowledge(self) -> dict[str, Any]:
        return self._agentic_knowledge.to_dict()

    # --- Phase 29: universal computer and device operation -----------------

    async def computer_status(self) -> dict[str, Any]:
        """Live device availability, the supervisor state and history counts."""
        report = await self.computer.devices.discover()
        return {
            **self.computer.status(),
            "devices": report.to_dict(),
            "supported_operations": list(report.supported_operations),
            "focused_loop": [
                "observe", "interpret", "plan", "act", "observe", "verify", "recover",
            ],
        }

    async def computer_observe(self, *, include_semantic: bool = True) -> dict[str, Any]:
        """Read-only observation through the same perception engine the loop uses."""
        return await self.computer.observe(include_semantic=include_semantic)

    async def plan_computer_task(self, objective: str) -> dict[str, Any]:
        """Prepare a plan and mint the token that authorises its execution."""
        plan = await self.computer.plan(objective)
        personal = await self.personal_memory.context_for(
            objective, access=self._personal_access(), budget_tokens=220
        )
        plan["personal_context"] = personal.text
        plan["personal_context_hits"] = [hit.to_dict() for hit in personal.hits]
        token = self._mint_approval(str(plan["objective"]), plan)
        plan["approval"] = {
            "required": bool(plan.get("requires_confirmation", False)),
            "token": token,
            "single_use": True,
            "ttl_seconds": self.approval_ttl_seconds,
            "note": "Execution requires this exact objective and this server-minted token.",
        }
        return plan

    async def execute_computer_task(
        self,
        objective: str,
        *,
        approval_token: str,
        context: Mapping[str, Any] | None = None,
        correlation_id: str = "",
    ) -> dict[str, Any]:
        """Execute a planned computer objective under a single-use token.

        The token is consumed before any input is sent, so a replayed request
        cannot re-run a task. Phase 27 receives the same state evidence as the
        ordinary agentic path; the operation history is written by the operator.
        """
        self._consume_approval(approval_token, objective)
        learning_started = time.perf_counter()
        run_context = dict(context or {})
        personal = await self.personal_memory.context_for(
            objective, access=self._personal_access(), budget_tokens=220
        )
        if personal.text:
            run_context.setdefault("personal_knowledge", personal.text)
            run_context.setdefault(
                "personal_knowledge_ids", [hit.record.id for hit in personal.hits]
            )
        result = await self.computer.run(
            objective,
            context=run_context,
            approved=True,
            correlation_id=correlation_id,
        )
        try:
            self._capture_agentic_learning(
                result.state,
                elapsed_ms=(time.perf_counter() - learning_started) * 1000.0,
            )
        except Exception:
            pass
        return result.to_dict()

    async def stop_computer_task(self, task_id: str = "") -> dict[str, Any]:
        """Emergency stop: no new input, and every held key/button is released."""
        return await self.computer.emergency_stop() if not task_id else await self.computer.cancel(task_id)

    def computer_history(self, *, limit: int = 20, status: str = "") -> dict[str, Any]:
        return {
            "summary": self.computer.history.summary(),
            "records": self.computer.history.list(limit=limit, status=status),
            "stores_screenshots": False,
            "stores_secrets": False,
        }

    def clear_computer_history(self) -> dict[str, Any]:
        return {"removed": self.computer.history.clear()}

    def resolve_computer_reference(
        self,
        text: str,
        *,
        ui_state: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Resolve a contextual phrase against the supplied or last observed UI."""
        state = None
        if ui_state is not None:
            try:
                from novacontrol.agentcore import UiState

                elements = []
                for item in ui_state.get("elements", []) or []:
                    if not isinstance(item, Mapping):
                        continue
                    from novacontrol.agentcore import UiElement

                    elements.append(
                        UiElement(
                            id=str(item.get("id", "")),
                            type=str(item.get("type", "other")),
                            text=str(item.get("text", "")),
                            location=tuple(item["location"]) if item.get("location") else None,
                            selector=str(item.get("selector", "")),
                        )
                    )
                state = UiState(
                    application=str(ui_state.get("application", "")),
                    window=str(ui_state.get("window", "")),
                    url=str(ui_state.get("url", "")),
                    elements=tuple(elements),
                    raw_text=str(ui_state.get("raw_text", "")),
                    metadata=dict(ui_state.get("metadata", {}) or {}),
                )
            except Exception:
                state = None
        return self.computer.resolve(text, ui_state=state).to_dict()

    def set_brain_mode(self, mode: str) -> dict[str, Any]:
        """Hot-swap the chat brain between auto, llm, scratch, and cloud.

        The brain is the source of truth for which provider runs; the setting is
        mirrored here so the choice survives restarts. Explore follows a model
        only when one was CHOSEN (`llm`/`cloud`); `auto` and `scratch` keep the
        built-in evidence engine, so a detected Ollama is never spent on
        research unless the user asked for it.
        """
        if mode not in BRAIN_MODES:
            raise ValueError(
                f"Unknown brain mode: {mode!r}. Valid modes: {', '.join(BRAIN_MODES)}"
            )
        self.brain.set_mode(mode)
        self._sync_explore_provider()
        self._sync_model_router()
        self.settings.update(brain_mode=mode)
        self.persist()
        return self.brain_status()

    def _sync_explore_provider(self) -> None:
        """Point Explore's synthesizer at the LOCAL engine unless a model was chosen.

        `auto` is local-first for research: a detected Ollama (or a configured
        cloud key) is an offer, not a decision. Explore hands its planning and
        synthesis to a model only in the explicitly chosen `llm` or `cloud`
        modes — the modes where the user has accepted the model's latency.
        `scratch`, `auto`, and an unconfigured model all pass None, which is the
        built-in evidence engine the app is designed around. Chat keeps its own
        auto behaviour; this function decides Explore only.

        Report caching is keyed on the synthesis provider, so a mode switch
        never serves a report synthesized by the OLD brain.
        """
        chosen = self.brain.mode in {"llm", "cloud"}
        provider = (
            self.brain.completion_provider
            if chosen and self.brain.provider_name != "scratch"
            else None
        )
        self.explore.explainer.set_completion_provider(provider)
        set_explore_cache_provider(self.explore, provider)

    def brain_status(self) -> dict[str, Any]:
        """What the UI's switch and AI Brain card render."""
        return {
            "mode": self.brain.mode,
            "effective_mode": self.brain.effective_mode,
            "provider": self.brain.provider_name,
            "model": self.brain.model_name,
            "model_configured": self.brain.model_configured,
            # Phase 14.2: whether the execution mode currently permits the
            # cloud slot at all — so a UI that offers "cloud" can say why the
            # switch landed on the local brain instead of pretending it worked.
            "cloud_allowed": self.brain.cloud_allowed,
            "execution_mode": self.privacy.mode.value,
            "cloud": self.cloud_llm_status(),
        }

    # --- Shared chat transcript (server-persisted, all clients) ---

    def chat_history(self) -> dict[str, Any]:
        """The persisted chat thread, oldest first (every client renders this)."""
        return {"turns": self.chat_transcript.turns()}

    def record_chat_turn(self, role: str, text: str, *, route: str = "") -> dict[str, Any]:
        """Append a client-reported turn (voice, CLI, anything not /ask)."""
        turn = self.chat_transcript.append(role, text, route=route)
        return {"recorded": turn is not None, "turns": len(self.chat_transcript.turns())}

    def import_chat_history(self, turns: list[dict[str, Any]]) -> dict[str, Any]:
        """One-time migration: merge a browser's localStorage thread into the
        shared transcript. Idempotent per (role, text, at) signature so a
        re-running migration can never duplicate turns."""
        existing = {
            (str(t.get("role")), str(t.get("text")), int(t.get("at") or 0))
            for t in self.chat_transcript.turns()
        }
        seen: set[tuple[str, str, int]] = set()
        fresh: list[dict[str, Any]] = []
        for turn in turns:
            if not isinstance(turn, dict):
                continue
            signature = (str(turn.get("role", "")), str(turn.get("text", "")), int(turn.get("at") or 0))
            if signature in existing or signature in seen:
                continue
            seen.add(signature)
            fresh.append(turn)
        if not fresh:
            return {"imported": 0, "total": len(self.chat_transcript.turns())}
        merged = self.chat_transcript.turns() + fresh
        self.chat_transcript.replace_all(merged)
        return {"imported": len(fresh), "total": len(self.chat_transcript.turns())}

    # --- Local brain model picker (Ollama) ---

    async def local_models(self) -> dict[str, Any]:
        """Models available on the local Ollama for the brain model picker.

        Always a fresh probe (never the boot-time snapshot): models pulled
        after boot must appear. ``picked`` is the persisted choice ("" =
        auto-pick), not necessarily the currently active model.

        The probe is a BLOCKING urlopen, so it runs in a worker thread with
        a short timeout — a dead Ollama costs the picker ~300ms and never
        freezes the event loop (SSE streams and every other route stay live).
        """
        stored = self._cloud_llm_store.read("cloud_llm") if self._cloud_llm_store is not None else {}
        available = await asyncio.to_thread(ollama_models, timeout=0.5)
        return {
            "available": available,
            "picked": str(stored.get("local_model", "")),
            "active_model": self.brain.model_name,
        }

    def set_local_model(self, model: str) -> dict[str, Any]:
        """Pin the LOCAL brain to a specific Ollama model (hot swap, no restart).

        Empty string clears the pick (back to auto-picking the best detected
        model). The choice persists in the same gitignored store as the cloud
        LLM config and re-arms at boot. Only a local provider is touched: a
        configured cloud LLM stays exactly where it is, and the current mode
        decides whether the swap takes effect immediately (auto/llm) or when
        the user switches back (cloud/scratch).
        """
        model = model.strip()
        available = ollama_models()
        if model and available and model not in available:
            # Membership is only enforced when Ollama ANSWERS: unreachable
            # Ollama must not block a pick (it re-arms via the lazy re-probe
            # when Ollama starts), but a live probe catching a typo should.
            raise ValueError(
                f"Model {model!r} is not available on the local Ollama. "
                "Pull it first, e.g. `ollama pull " + model + "`."
            )
        stored = self._cloud_llm_store.read("cloud_llm") if self._cloud_llm_store is not None else {}
        self._cloud_llm_store.write("cloud_llm", {**stored, "local_model": model})
        provider = build_ollama_provider(model=model)
        if provider is None:
            # Persisted anyway: the pick re-arms via the lazy re-probe when
            # Ollama starts. With no Ollama now there is nothing to swap onto.
            return self.brain_status()
        self.brain.set_local_provider(provider)
        self._sync_explore_provider()
        self._sync_model_router()
        self.persist()
        return self.brain_status()

    # --- Cloud LLM (ChatGPT / Gemini / Groq / …) ---

    def cloud_llm_presets(self) -> list[dict[str, str]]:
        """Provider picker metadata for the Settings panel (no secrets)."""
        return cloud_llm_presets()

    def cloud_llm_status(self) -> dict[str, Any]:
        """Configured cloud LLM summary. The API key is NEVER included — only
        a redacted tail, so no endpoint can leak it."""
        provider = self.brain.cloud_provider_name
        if not provider:
            return {"configured": False}
        preset = get_cloud_preset(provider.split(":", 1)[-1])
        # Lifetime telemetry from the live provider object (usage accumulates
        # on every completion; last_error holds the most recent failure).
        live = self.brain._cloud_provider
        usage = getattr(live, "usage", None)
        last_error = str(getattr(live, "last_error", "") or "")
        return {
            "configured": True,
            "provider": provider.split(":", 1)[-1],
            "label": preset["label"] if preset else provider,
            # The CONFIGURED model, shown whether or not Cloud is the active
            # mode: the Settings card describes what is saved, and the Brain
            # switch plus the status line carry what is actually running.
            "model": str(getattr(live, "model", "") or ""),
            "api_key_hint": self._redacted_cloud_key(),
            "usage": dict(usage) if isinstance(usage, dict) else None,
            "last_error": last_error,
        }

    def _redacted_cloud_key(self) -> str:
        stored = self._cloud_llm_store.read("cloud_llm") if self._cloud_llm_store is not None else {}
        key = str(stored.get("api_key", ""))
        return _redact_key(key) if key else ""

    def set_cloud_llm(self, provider_id: str, api_key: str, *, model: str = "") -> dict[str, Any]:
        """Install a cloud LLM (ChatGPT/Gemini/Groq/…) as the active brain.

        The provider + key persist locally (data/cloud_llm.json, gitignored);
        the key is only ever sent to the provider's own endpoint.
        """
        preset = get_cloud_preset(provider_id)
        if preset is None:
            raise ValueError(
                f"Unknown cloud LLM provider: {provider_id!r}. "
                f"Valid providers: {', '.join(row['id'] for row in CLOUD_LLM_PRESETS)}"
            )
        if not api_key.strip():
            raise ValueError("An API key is required to configure a cloud LLM.")
        # Paste-time format gate: a key that cannot be valid for this
        # provider (the Vertex-token-vs-AI-Studio-key mixup) is rejected
        # here, before anything is stored or the brain is switched.
        validate_cloud_key(provider_id, api_key)
        provider = build_cloud_provider(provider_id, api_key, model=model)
        assert provider is not None  # preset + non-empty key are validated above
        if self._cloud_llm_store is not None:
            self._cloud_llm_store.write("cloud_llm", {"provider": provider_id, "api_key": api_key.strip(), "model": model.strip()})
        # Installing a key only STORES it: the brain stays on whatever mode the
        # user is running (local by default) until they pick Cloud themselves in
        # the Brain switch. Auto-switching here is how a pasted key silently
        # became the brain for every chat and research request, cloud latency
        # and all.
        self.brain.set_cloud_provider(provider)
        self._sync_explore_provider()
        self._sync_model_router()
        self.persist()
        return self.brain_status()

    def clear_cloud_llm(self) -> dict[str, Any]:
        """Remove the stored cloud LLM config and its API key."""
        if self._cloud_llm_store is not None:
            self._cloud_llm_store.write("cloud_llm", {})
        self.brain.set_cloud_provider(None)
        self._sync_explore_provider()
        self._sync_model_router()
        self.persist()
        return self.brain_status()

    async def test_cloud_llm(self, provider_id: str, api_key: str, *, model: str = "") -> dict[str, Any]:
        """Ping a cloud provider with the PASTED key — before saving anything.

        Builds a throwaway provider (same construction path the real connect
        uses, so what is tested is exactly what would be stored) and sends one
        tiny completion. NOTHING is persisted and the brain is untouched: a
        failed test must not leave half-configured state behind. The response
        is honest about which stage failed: unreachable, auth rejected, or
        model unknown.
        """
        preset = get_cloud_preset(provider_id)
        if preset is None:
            raise ValueError(
                f"Unknown cloud LLM provider: {provider_id!r}. "
                f"Valid providers: {', '.join(row['id'] for row in CLOUD_LLM_PRESETS)}"
            )
        if not api_key.strip():
            raise ValueError("Paste an API key to test first.")
        # Same paste-time format gate as connect: catch impossible keys
        # before spending a network round-trip on a guaranteed 404/401.
        validate_cloud_key(provider_id, api_key)
        provider = build_cloud_provider(provider_id, api_key, model=model)
        assert provider is not None  # preset + non-empty key are validated above
        try:
            answer = await asyncio.wait_for(
                provider.complete([{"role": "user", "content": "Reply with the single word: ok"}], max_tokens=8),
                timeout=20.0,
            )
        except asyncio.TimeoutError as exc:
            raise ValueError(f"{preset['label']} did not respond within 20s — check your network or try later.") from exc
        except Exception as exc:  # noqa: BLE001 - every provider error is user-facing here
            raise ValueError(f"{preset['label']} rejected the connection: {type(exc).__name__}: {exc}") from exc
        answer = (answer or "").strip()
        return {
            "ok": True,
            "provider": provider_id,
            "label": preset["label"],
            "model": getattr(provider, "model", ""),
            "sample": answer[:80],
            "saved": False,
        }

    # -- Vision model configuration -----------------------------------

    # Namespaces in the same gitignored JsonStateStore as the chat cloud LLM:
    # keys never leave this machine except to the provider's own endpoint.
    _VISION_LLM_NAMESPACE = "vision_llm"

    def vision_llm_status(self) -> dict[str, Any]:
        """Configured vision model summary. The key is NEVER included — only a
        redacted tail — so no endpoint can leak it."""
        provider = self._vision_provider
        if provider is None:
            return {"configured": False}
        name = str(getattr(provider, "name", ""))
        surface = name.split(":", 1)[-1] if ":" in name else name
        stored = self._cloud_llm_store.read(self._VISION_LLM_NAMESPACE) if self._cloud_llm_store is not None else {}
        preset = get_cloud_preset(surface)
        return {
            "configured": True,
            "provider": surface,
            "label": ("Ollama (local)" if surface == "ollama" else (preset["label"] if preset else surface)),
            "model": str(getattr(provider, "model", "")),
            "api_key_hint": _redact_key(str(stored.get("api_key", ""))) if stored.get("api_key") else "",
        }

    def set_vision_llm(self, provider_id: str, credential: str = "", *, model: str = "") -> dict[str, Any]:
        """Install a multimodal model for the vision layer (hot swap, no restart).

        ``ollama`` probes the running instance for a vision model (llava,
        llama3.2-vision, …); a cloud preset id (openai/gemini/openrouter) uses
        the same key shape as the chat cloud LLM. The provider is swapped into
        every vision consumer: the desktop runner's element locator, the
        VisionController, and the agentcore perception engine.
        """
        provider, reason = build_vision_provider(provider_id, credential, model=model)
        if provider is None:
            raise ValueError(reason)
        if self._cloud_llm_store is not None:
            self._cloud_llm_store.write(
                self._VISION_LLM_NAMESPACE,
                {"provider": provider_id, "api_key": credential.strip(), "model": model.strip()},
            )
        self._apply_vision_provider(provider)
        return self.vision_llm_status()

    def clear_vision_llm(self) -> dict[str, Any]:
        """Remove the stored vision model config; the layer returns to OCR-only."""
        if self._cloud_llm_store is not None:
            self._cloud_llm_store.write(self._VISION_LLM_NAMESPACE, {})
        self._apply_vision_provider(None)
        return self.vision_llm_status()

    def _apply_vision_provider(self, provider: object | None) -> None:
        """Swap the vision provider into every consumer that locates elements.

        Boot-time wiring happens in __init__; this is the runtime path used by
        set/clear so a model can be installed or removed without a restart.
        """
        self._vision_provider = provider
        # 1. The desktop runner's locate_element (guided clicks).
        self.desktop.runner.vision_provider = provider
        # 2. The VisionController (describe/verify surface).
        self.vision.set_llm_provider(provider)
        # 3. The agentcore perception engine.
        self.agentic.perception._provider = provider
        # 4. The Phase 6 pipeline — re-resolved through configuration, so an
        #    operator who set `vision.provider: none` keeps that refusal even
        #    while a model is installed for the desktop's own element location.
        self.vision_manager.set_provider(self._vision_pipeline_provider())

    def _vision_pipeline_provider(self) -> VisionProvider:
        """The vision provider the pipeline should use, from configuration.

        The preference order is the whole design, so it is written down once:

        1. ``vision.provider: none`` wins over everything. A deployment that
           must not run a vision model says so, and installing one for the
           desktop's element locator must not quietly change that.
        2. A dedicated vision model an operator configured — it exists precisely
           because the chat brain is usually a text model that cannot see.
        3. A LOCAL model pinned by name in configuration.
        4. Whatever the MODEL MANAGER selects for a capability requirement of
           ``{VISION}`` — the capability registry, not a name. The runtime is
           asked what it actually offers first, so an undeclared vision build
           that was pulled five minutes ago is selectable, and a text-only
           build that merely LOOKS multimodal is not (see
           ``models/profiles.py``); the pool is what is installed, so a model
           that is not there cannot be chosen.
        5. Whatever the chat brain happens to be. On a default install that is
           the Echo fallback, which resolves to the honest null provider.

        Nothing here can make a text model into a vision model: the capability
        gate in ``build_vision_provider`` refuses one, so a machine with only a
        text brain reports ``available: false`` instead of inventing what a
        screenshot contains.
        """
        settings = self.config.vision
        if settings.provider == "none":
            return NullVisionProvider()
        if self._vision_provider is not None:
            return build_vision_pipeline_provider(self._vision_provider)
        if settings.model:
            local = build_ollama_provider(model=settings.model)
            if local is not None and provider_supports_vision(local):
                return build_vision_pipeline_provider(
                    local, name="ollama", model=settings.model
                )
        selected = self._selected_vision_model()
        if selected:
            local = build_ollama_provider(model=selected)
            # A SECOND gate, deliberately: the manager chose by declared and
            # runtime-reported capability, and this checks the built provider
            # really can carry an image. Selection says what SHOULD see; only the
            # provider can say what does.
            if local is not None and provider_supports_vision(local):
                return build_vision_pipeline_provider(
                    local, name="ollama", model=selected
                )
        return build_vision_pipeline_provider(self.brain.completion_provider)

    def _selected_vision_model(self) -> str:
        """The model the capability registry picks for a vision requirement.

        Called once, while the pipeline is being wired: the runtime is asked to
        describe its models (bounded — see ``refresh_capabilities``), the
        registry is reconciled with the answers, and the smallest model that
        declares ``VISION`` wins. Returns "" when the runtime is unreachable or
        nothing declares vision, which is what leaves the decision to the
        remaining fallbacks rather than pinning a model that is not there.
        """
        if ollama_disabled() and self.model_manager.provider_name() == "ollama":
            # The operator (or the test harness) switched local-runtime probing
            # off. Honouring it only in the chat brain's own builder made every
            # app construction in a test run spend seconds per socket attempt
            # here, so vision selection takes the same gate as boot resolution.
            # Scoped to the LOCAL runtime: an injected provider (a test's fake,
            # or a different backend) is not behind that socket and must still
            # answer the selection question.
            return ""
        try:
            self.model_manager.refresh_capabilities()
            selection = self.model_manager.select_for_request(requires_vision=True)
        except Exception:  # pragma: no cover - a probe must never block boot
            return ""
        return selection.model if selection.route == "local" else ""

    def _restore_vision_provider(self) -> None:
        """Boot-time restore of a persisted vision model (never raises)."""
        stored = self._cloud_llm_store.read(self._VISION_LLM_NAMESPACE) if self._cloud_llm_store is not None else {}
        provider_id = str(stored.get("provider", ""))
        if not provider_id:
            return
        provider, _reason = build_vision_provider(
            provider_id,
            str(stored.get("api_key", "")),
            model=str(stored.get("model", "")),
        )
        if provider is not None:
            self._apply_vision_provider(provider)

    async def start(self) -> None:
        await self.runtime.start()
        try:
            await self.personal_memory.load()
        except Exception:
            # A memory index that cannot be rebuilt is reported by status(); it
            # must not prevent the rest of the application from starting.
            self.personal_memory.last_error = "personal knowledge index could not be loaded"
        self._start_automation_ticker()
        self._start_product_autonomy_ticker()
        self._start_operations_ticker()
        self._start_self_management_ticker()

    async def stop(self) -> None:
        self._stop_self_management_ticker()
        self._stop_operations_ticker()
        self._stop_product_autonomy_ticker()
        self._stop_automation_ticker()
        # NovaForge sessions go first: stopping one releases held input through
        # the verified path while the desktop worker is still alive, and writes
        # the final record before the store's owner shuts down. The call is
        # best-effort, so a session that cannot close never blocks shutdown. The
        # BENCHMARK LAB goes before the manager: it owns the active session and
        # must finalize its run record (as ABORTED) before the manager closes the
        # session underneath it.
        # An experiment orchestrates evaluations, so it stops FIRST: cancelling
        # the arms before the records they poll are closed is the only order that
        # leaves a truthful experiment record behind.
        # A closed loop acts through the manager, so it is asked to stop BEFORE
        # the manager closes the session: a loop still deciding would see its
        # next action refused and record a refusal that was really a shutdown.
        for cancel in getattr(self, "_novaforge_loops", {}).values():
            cancel.set()
        await self.novaforge_experiments.shutdown()
        await self.novaforge_benchmarks.shutdown()
        # The evaluation reads the benchmark's terminal state, so it is closed
        # AFTER the benchmark and before the manager releases the session.
        await self.novaforge_evaluations.shutdown()
        await self.novaforge.shutdown()
        self.persist()
        # Plugins go first, and in the safe order: an enabled one is disabled
        # (its tools stop being callable) before shutdown runs, so nothing a
        # plugin holds is released while the system still advertises it.
        await self.plugins.unload_all()
        # Phase 25: release every held environment input and shut the adapters
        # down BEFORE the runtime stops. A held input outliving the process is
        # the one leak an embodied session must not leave behind.
        self.embodied.close()
        # Phase 26: flush the stored evaluation runs before the store goes away.
        # A run that finished but was never written is a result nobody can
        # reproduce tomorrow.
        self.generalization.close()
        # A running computer task must stop before its runner does: stop the
        # supervisor first so no action can be started against a closing worker.
        await self.computer.close()
        # The desktop capture worker is a long-lived process: closing it here is
        # what keeps "a reusable capture resource" from becoming "a stray
        # PowerShell nobody remembers starting".
        await self.desktop.close()
        await self.browser.close()
        await self.runtime.stop()

    def persist(self) -> None:
        if self.state_store is None:
            return
        self.state_store.write("scheduler", self.scheduler.to_dict())
        self.state_store.write("projects", self.projects.to_dict())
        self.state_store.write("knowledge", self.knowledge.to_dict())
        # Phase 11: the index survives a restart — sources, chunks and the active
        # project. Vectors are recomputed locally on load (cheap for the default
        # hashing backend), so no model has to be resident to reopen this.
        self.state_store.write("knowledge_index", self.knowledge_engine.to_dict())
        self.state_store.write("automation", self.automation.to_dict())
        # Phase 13: a stored schedule outlives the process — a task approved
        # today still runs tomorrow, with its failure count and its run history.
        self.state_store.write("automation_tasks", self.automation_engine.to_dict())
        # Phase 30: objectives, verified checkpoints, progress and notification
        # state outlive the process. This is what makes a resume a resume rather
        # than a fresh start.
        self.state_store.write("operations", self.operations.to_dict())
        # Phase 31: the catalog, its evidence and its checkpoints survive too.
        # A validated skill that vanished on restart would make every transfer
        # a fresh acquisition, which is the thing this phase exists to avoid.
        self.state_store.write("skills", self.skill_service.to_dict())
        self.state_store.write("tasks", self.tasks.to_dict())
        self.state_store.write("settings", self.settings.to_dict())
        # Phase 22: the world survives a restart — versions, transitions and
        # observation REFERENCES (never contents), one key per world id.
        self.world.save()
        # Phase 23: the learning objectives survive too — hypotheses, experiment
        # specs and statuses, run comparisons, evidence REFERENCES, budget usage and
        # learned rules. One key per objective, so a corrupt record costs only the
        # objective it belongs to.
        self.learning.save()
        # Phase 27: the bounded learning corpus survives too — experiences,
        # derived signals, strategy versions and open proposals.
        self.continual.flush()
        # Phase 28: the collaboration task graph survives too. Every wave already
        # flushes completed subtasks; this is the final snapshot for a task that
        # was still running when the process stopped.
        self.collaboration.flush()
        # Phase 24: the goals survive too — their stated conditions, asserted
        # initial state, budgets and the decomposition each was planned from. One
        # key per goal, so a corrupt record costs only the goal it belongs to. A
        # restored goal comes back UNPLANNED: a plan is selected by planning, and
        # restoring one would claim a decision this process never made.
        for _goal in self.goals.goals():
            self.goals.save(_goal.goal_id)
        # Phase 25: the sessions survive too — their objective, status, verdict,
        # trajectory and evaluation, one key for all of them. What comes back is
        # INTERRUPTED with ``needs_revalidation`` set, because a session whose
        # environment was never reconnected must not send an input.
        for _session in self.embodied.sessions():
            self.embodied.save(_session.session_id)
        # Phase 26: the runs survive too — their settings, seed, results,
        # failure classifications and leakage verdict, one key for all of them.
        # The manager writes on every run and flushes again here, so an
        # evaluation that completed but had not yet been flushed is not lost to
        # a restart.
        self.generalization.close()

    # -- Global Intelligence Layer --------------------------------------------

    # The ONE place raw language is interpreted. Every handler below consumes
    # the structured intent this produces — no subsystem re-parses text.
    # Intent -> executor key. The table itself lives in the decision layer
    # (decision/routing.py), because "this intent is carried out by that
    # subsystem" IS a decision rather than application policy. This is a view of
    # it, under the name existing callers and tests already use, so there is
    # still exactly one table.
    _GIL_ROUTES: dict[IntentName, str] = INTENT_HANDLERS

    # Handler keys used by _GIL_ROUTES -> BrainIntent values (the legacy
    # handler table). One adapter keeps the two vocabularies decoupled.
    _GIL_HANDLER_KEYS: dict[str, BrainIntent] = {
        "desktop": BrainIntent.DESKTOP_AUTOMATION,
        "phone": BrainIntent.PHONE_CONTROL,
        "browser": BrainIntent.BROWSER_AUTOMATION,
        "explore": BrainIntent.EXPLORE,
        "chat": BrainIntent.CHAT,
        "plan": BrainIntent.PLAN,
        "memory": BrainIntent.MEMORY,
        "project": BrainIntent.PROJECT,
        "self_improvement": BrainIntent.SELF_IMPROVEMENT,
        "agent": BrainIntent.AGENT,
        "system": BrainIntent.SYSTEM_STATUS,
        "vision": BrainIntent.VISION,
    }

    # ── Phase 33: adaptive routing surface ──────────────────────────────

    def _router_adapter(self, endpoint: ModelEndpoint) -> object | None:
        """Build the real completion adapter for an endpoint, on demand.

        A local endpoint is served by the SAME Ollama provider constructor the
        brain uses, pinned to that endpoint's model. A cloud endpoint uses the
        live provider object the user installed. No key is read or returned
        here, and a provider that is not actually configured yields ``None``
        rather than an object that would fail later.
        """
        record = self.model_router.providers.get(endpoint.provider_id)
        if record is None:
            return None
        if record.kind is ProviderKind.LOCAL:
            if ollama_disabled():
                return None
            return build_ollama_provider(model=endpoint.model)
        if self.brain.cloud_provider_name and self.brain.cloud_provider_name == endpoint.provider_id:
            return self.brain._cloud_provider
        if getattr(self, "_router_cloud_provider_id", "") == endpoint.provider_id:
            return self.brain._cloud_provider
        return None

    def _attach_model_router(self) -> None:
        """Keep the brain's optional router attached to the live catalogue.

        Boot order and lazy upgrades both matter here: a persisted scratch mode
        leaves the brain on Echo at boot, and a later switch to llm/auto (or a
        lazy Ollama upgrade) must not keep answering through the old provider
        while the router sits idle.
        """
        if getattr(self, "model_router", None) is None or getattr(self, "brain", None) is None:
            return
        if self.brain.model_configured and self.model_router.executable():
            self.brain.set_model_router(self.model_router)
        else:
            self.brain.set_model_router(None)

    def _handle_provider_upgrade(self, provider: object) -> None:
        """One callback for a lazy local-model upgrade.

        Explore and adaptive routing both hold their own provider references;
        updating only one leaves Chat routed while research still uses the old
        provider (or the reverse).
        """
        del provider  # the provider is already installed on the brain
        self._sync_explore_provider()
        self._sync_model_router()

    def _sync_model_router(self) -> None:
        """Register only the endpoints that are live and configured right now.

        The catalogue is deliberately not filled with every declaration in the
        configuration: a declaration says what a model WOULD be able to do, not
        that it is installed or that its provider can be reached today. Runtime
        discovery can add installed models through
        :meth:`AdaptiveModelRouter.sync_local_models` once the manager has
        actually probed them.
        """
        router = self.model_router
        provider_id = str(self.model_manager.provider_name() or "ollama").lower()
        # In explicit cloud mode the brain's active provider is the cloud model;
        # registering its name under the LOCAL provider would send cloud traffic
        # to the local runtime (and make a local-only route look available).
        local_model = (
            self.brain.model_name
            if self.brain.model_configured and self.brain.mode != "cloud"
            else ""
        )
        if local_model:
            router.register_provider(
                ProviderRecord(
                    provider_id=provider_id,
                    label=f"{provider_id} (local)",
                    kind=ProviderKind.LOCAL,
                    models=(local_model,),
                    notes="local runtime; provider charge is zero",
                )
            )
            profiles: list[ModelProfile] = [
                self.model_manager.registry.profile_for(local_model, provider=provider_id)
            ]
            # Discover the REST of the installed local models as well, not just
            # the chat brain: a vision model that is already pulled must be
            # selectable for an image task without becoming the chat brain.
            # The runtime is asked at most once every 30 s on this sync path.
            discovered_live = False
            if not ollama_disabled() and (time.monotonic() - self._router_catalog_refreshed_at) > 30:
                try:
                    self.model_manager.refresh_capabilities()
                    discovered = list(self.model_manager.discover())
                    if discovered:
                        profiles = discovered
                        discovered_live = True
                    self._router_catalog_refreshed_at = time.monotonic()
                except Exception:
                    pass
            for profile in profiles:
                if not str(profile.name).strip():
                    continue
                modalities = ["text"]
                if ModelCapability.VISION in profile.capabilities:
                    modalities.append("image")
                router.register_endpoint(
                    ModelEndpoint(
                        provider_id=provider_id,
                        model=profile.name,
                        profile=replace(profile, provider=profile.provider or provider_id),
                        family="",
                        input_modalities=tuple(modalities),
                        context_length=profile.context_length,
                        pricing_per_1m_input=0.0,
                        pricing_per_1m_output=0.0,
                        metadata_source="runtime-reported"
                        if profile.runtime_confirmed
                        else "declared"
                        if profile.declared
                        else "inferred",
                    )
                )
            if discovered_live:
                # The runtime answered, so models missing from its answer are
                # gone from selection too (not merely hidden from the list).
                router.prune_local_models(provider_id, {profile.name for profile in profiles})
        stored = (
            self._cloud_llm_store.read("cloud_llm")
            if self._cloud_llm_store is not None
            else {}
        )
        preset_id = str(stored.get("provider", "") or "")
        cloud_model = str(stored.get("model", "") or "") or str(
            getattr(self.brain._cloud_provider, "model", "") or ""
        )
        provider_key = (
            f"cloud:{preset_id}"
            if preset_id and cloud_model and self.brain.cloud_provider_name
            else ""
        )
        previous_cloud = getattr(self, "_router_cloud_provider_id", "")
        previous_cloud_model = getattr(self, "_router_cloud_model", "")
        # Do not remove and re-add the SAME cloud provider on every sync: that
        # would erase its measured health and the user's enable/disable switch.
        if previous_cloud and previous_cloud != provider_key:
            router.remove_provider(previous_cloud)
            previous_cloud = ""
            previous_cloud_model = ""
            self._router_cloud_provider_id = ""
            self._router_cloud_model = ""
        if provider_key:
            preset = get_cloud_preset(preset_id) or {}
            if previous_cloud == provider_key and previous_cloud_model != cloud_model:
                # The model changed inside the same provider: replace only the
                # stale endpoint, keeping provider health and the user switch.
                router.remove_endpoint(provider_key, previous_cloud_model)
            router.register_cloud_model(
                provider_id=provider_key,
                model=cloud_model,
                label=str(preset.get("label") or preset_id),
                adapter=self.brain._cloud_provider,
                base_url=str(preset.get("base_url") or ""),
                limitations=("capabilities not reported; text-only transport",),
            )
            self._router_cloud_provider_id = provider_key
            self._router_cloud_model = cloud_model
        elif previous_cloud:
            router.remove_provider(previous_cloud)
            self._router_cloud_provider_id = ""
            self._router_cloud_model = ""
        # A privacy mode can close the cloud slot; a user preference can close
        # it too. Sync must not silently re-open a switch the user closed.
        router.preferences = replace(
            router.preferences,
            allow_cloud=bool(self.brain.cloud_allowed and router.preferences.allow_cloud),
        )
        self._attach_model_router()

    def _agent_model_assignment(
        self,
        role: Any,
        goal: str,
        context: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        """Phase 33/28: the model a role's subtask should use, with evidence.

        The role selects a task SHAPE (coding, research, document analysis,
        planning, device work); the router then selects by capability and
        measured evidence exactly as it does for chat. Agent context never
        grants a capability by itself.
        """
        role_name = str(getattr(role, "value", role) or "").lower()
        shapes = {
            "coding": ("debug this failing test in the project", False),
            "debug": ("debug this failing test in the project", False),
            "testing": ("debug this failing test and verify the fix", False),
            "verification": ("review the implementation and verify the result", False),
            "research": ("research and compare sources for this question", False),
            "data_analysis": ("analyse this document and summarise the findings", False),
            "documentation": ("summarise this document and write the overview", False),
            "review": ("review this document and identify problems", False),
            "planning": ("plan a complex multi-step project", False),
            "browser": ("navigate to the page and extract its content", True),
            "desktop_automation": ("open the application and perform the action", True),
        }
        text, needs_tools = shapes.get(role_name, (goal or "answer the request", False))
        try:
            decision = self.model_router.route(
                f"{text}. {goal}".strip(),
                local_only=not self.brain.cloud_allowed,
                requires_tools=needs_tools,
                record=False,
            )
        except Exception:
            return None
        if not decision.found:
            return None
        return {
            **decision.to_dict(),
            "assigned_role": role_name,
            "context_keys": sorted(str(key) for key in context)[:12],
        }

    def _routing_preferences(self, text: str) -> dict[str, Any]:
        """The bounded Phase 32 projection for Phase 33, with a safe fallback.

        Routing must never fail because memory is unavailable, still loading or
        contains a malformed record. The returned mapping is data only; it
        cannot grant a capability or authorize cloud execution.
        """
        service = getattr(self, "personal_memory", None)
        if service is None:
            return unavailable_context(
                text, reason="personal knowledge service is not configured"
            ).to_dict()
        try:
            context = service.routing_preferences(text)
        except Exception as exc:  # a memory fault must not break model selection
            return unavailable_context(
                text,
                reason=f"personal knowledge read failed: {type(exc).__name__}",
            ).to_dict()
        if not isinstance(context, dict):
            return unavailable_context(
                text, reason="personal knowledge returned an invalid context"
            ).to_dict()
        return context

    def _routing_intent(self, text: str) -> Any | None:
        """The existing fast NLU intent, or None when it cannot be resolved.

        Adaptive routing is not a second understanding layer: it consumes the
        same intent the request path already computes, so a deterministic
        task is classified as one. A failure here leaves the router's own
        text classification in charge rather than failing the request.
        """
        try:
            understood = self.intelligence.understand(text)
            structured = getattr(understood, "intent", understood)
            return getattr(structured, "intent", structured)
        except Exception:
            return None

    def adaptive_model_status(self) -> dict[str, Any]:
        """Providers, endpoints, preferences, measured health and last route."""
        self._sync_model_router()
        return self.model_router.status()

    def model_routing_history(self, limit: int = 20) -> dict[str, Any]:
        return self.model_router.routing_history(limit)

    def route_model(
        self,
        text: str,
        *,
        has_image: bool = False,
        local_only: bool = False,
        requires_tools: bool = False,
        requires_structured_output: bool = False,
        latency_sensitivity: str = "",
    ) -> dict[str, Any]:
        """The selection for one request, including rejected candidates."""
        self._sync_model_router()
        # Use the SAME fast understanding the request path uses. Without this,
        # a tool-answerable question ("what is my RAM usage?") was previewed as
        # a model task while /ask answered it deterministically in milliseconds.
        intent = self._routing_intent(text)
        memory_context = self._routing_preferences(text)
        started = time.perf_counter()
        decision = self.model_router.route(
            text,
            intent=intent,
            has_image=has_image,
            local_only=local_only or not self.brain.cloud_allowed,
            requires_tools=requires_tools,
            requires_structured_output=requires_structured_output,
            latency_sensitivity=latency_sensitivity,
            memory_preferences=memory_context.get("preferences"),
            memory_context=memory_context,
        )
        return {
            **decision.to_dict(),
            "selection_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }

    async def route_model_complete(
        self,
        text: str,
        *,
        messages: list[Mapping[str, str]] | None = None,
        timeout_seconds: float | None = None,
        local_only: bool = False,
        **provider_kwargs: Any,
    ) -> dict[str, Any]:
        """Execute one routed completion with the real adapters and fallbacks."""
        self._sync_model_router()
        body = list(messages or [{"role": "user", "content": text}])
        intent = self._routing_intent(text)
        memory_context = self._routing_preferences(text)
        started = time.perf_counter()
        restricted = bool(local_only or not self.brain.cloud_allowed)
        outcome = await self.model_router.complete(
            body,
            text=text,
            intent=intent,
            local_only=restricted,
            memory_preferences=memory_context.get("preferences"),
            memory_context=memory_context,
            timeout_seconds=timeout_seconds,
            **provider_kwargs,
        )
        return {
            **outcome.to_dict(),
            "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 3),
            "provider_switched": bool(outcome.fallback_used),
            "local_only": restricted,
            "memory_context": memory_context,
        }

    def configure_model_routing(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Apply real routing controls (cost, latency, concurrency, preference)."""
        changes = dict(payload)
        if changes.get("allow_cloud") is True and not self.brain.cloud_allowed:
            raise ValueError(
                "privacy mode does not allow cloud routing; enable cloud in Privacy first"
            )
        return self.model_router.configure_preferences(**changes)

    def set_model_provider_enabled(self, provider_id: str, enabled: bool) -> dict[str, Any]:
        return self.model_router.set_provider_enabled(provider_id, enabled)

    def model_routing_policy(self) -> dict[str, Any]:
        return {
            "proposal": self.model_router.propose_policy(),
            "active": self.model_router.status()["policy"],
            "performance": self.model_router.performance(),
            "history": self.model_router.observations(limit=25),
        }

    def activate_model_routing_policy(self) -> dict[str, Any]:
        return self.model_router.activate_policy()

    def rollback_model_routing_policy(self) -> dict[str, Any]:
        return self.model_router.rollback_policy()

    # ── Model + hardware lifecycle ──────────────────────────────────────

    async def model_status(self) -> dict[str, Any]:
        """Resident models, available memory, and the exclusivity policy.

        This machine has 16 GB of RAM and a chat model and a vision model each
        want a large slice of it, so the manager is exclusive by default: one
        model resident at a time. The probe talks to the runtime, so it runs in
        a worker thread — a status call must never stall the event loop.
        """
        manager = self.intelligence.model_manager
        # ONE snapshot for this whole read: the health block and the routing
        # report below it need the same two runtime facts, and asking each of
        # them separately costs two more bounded probes on a machine with no
        # runtime. Same defect as D4, so the same fix.
        probes = ModelProbeSnapshot()
        status = await asyncio.to_thread(manager.get_model_status)
        # Phase 7's readout, measured off the event loop: what is resident, what
        # the machine has, and which model the capability registry would choose
        # for each kind of work. The lifecycle layer above still reports the
        # runtime's own view, so the two can be compared rather than trusted.
        health = await asyncio.to_thread(self.model_manager.health, snapshot=probes)
        # The keep-alive sweep runs HERE, in a worker thread, on the status read
        # every client already polls — there is no timer thread in this process,
        # and inventing one would be a second policy nobody asked for. Under the
        # default policy (no idle window) it returns before touching the runtime,
        # so an unconfigured install pays nothing; a deployment that configured
        # "keep it warm for N minutes" gets the release applied the next time
        # anyone asks about the models (and on every explicit load).
        expired = await asyncio.to_thread(self.model_manager.enforce_keep_alive)
        return {
            **status.to_dict(),
            "exclusive": manager.exclusive,
            "keep_alive_expired": list(expired),
            "chat_model": self.brain.model_name,
            "vision_model": str(self.vision_llm_status().get("model", "") or ""),
            "local_models": list(await asyncio.to_thread(manager.get_models)),
            "pipeline": await asyncio.to_thread(self._vision_pipeline_report),
            "manager": health,
            "selections": await asyncio.to_thread(
                self._model_routing_report, snapshot=probes
            ),
            # Phase 33: provider/endpoint catalogue and selection controls are
            # part of the same model readout, not a separate management plane.
            "routing": self.adaptive_model_status(),
        }

    def _vision_pipeline_report(self) -> dict[str, Any]:
        """Which model the vision pipeline is actually wired to, and which one
        the capability registry would choose for it.

        Two different facts, reported side by side on purpose: the FIRST is what
        the next screenshot will be read by (resolved at boot and swappable by an
        operator), the SECOND is what a fresh resolution would pick now. A
        disagreement means a model was installed or removed since boot, which is
        exactly what an operator looking at this panel needs to see.
        """
        status = dict(self.vision_manager.status())
        return {
            "vision_model": self._selected_vision_model(),
            "pipeline_model": str(getattr(self.vision_manager.provider, "model", "") or ""),
            "provider": str(getattr(self.vision_manager.provider, "name", "") or ""),
            "available": bool(getattr(self.vision_manager.provider, "available", False)),
            "reader": str(status.get("reader", "") or ""),
            "prefer_ocr": self.config.vision.prefer_ocr,
        }

    def _model_routing_report(
        self, *, snapshot: ModelProbeSnapshot | None = None
    ) -> dict[str, Any]:
        """What the manager would choose for each kind of work, right now.

        The five questions the specification's example flows ask, answered from
        capabilities and measured resources: plain reasoning, coding, vision,
        vision with tools, and the strongest local model. ``route`` says whether
        the answer is a local model, the cloud, or nothing — the three outcomes
        a caller has to distinguish.

        ONE :class:`ModelProbeSnapshot` is shared by all five questions, because
        they need the same two runtime facts (what exists, what is resident) and
        asking per question cost ten bounded HTTP probes on a machine with no
        runtime — each waiting out its own socket timeout, measured at 22.1 s
        for this endpoint. A caller that also reads the runtime block beside
        this report may SUPPLY the snapshot, so the whole request shares one
        budget; otherwise one is created and owned here. Either way it is scoped
        to this single call and never outlives it, so the next report probes the
        runtime again and a model pulled later is still found without a restart.
        Two concurrent reports each hold their own, so neither can serve the
        other a stale answer.
        """
        probes = snapshot if snapshot is not None else ModelProbeSnapshot()
        report: dict[str, Any] = {}
        for label, kwargs in (
            ("reasoning", {"needs_reasoning": True}),
            ("coding", {"needs_coding": True}),
            ("vision", {"requires_vision": True}),
            ("vision_tools", {"requires_vision": True, "needs_tools": True}),
            ("strongest", {"needs_reasoning": True, "latency_preference": "quality"}),
        ):
            try:
                report[label] = self.model_manager.select_for_request(
                    snapshot=probes, **kwargs
                ).to_dict()
            except Exception:  # pragma: no cover - a readout must never throw
                report[label] = {}
        return report

    async def intelligence_model_report(self) -> dict[str, Any]:
        """The model half of ``GET /intelligence``, on ONE probe budget.

        The runtime block and the routing report beside it need the same two
        runtime facts, so they share one :class:`ModelProbeSnapshot` and the
        whole read asks the runtime once per fact. On a machine with no local
        runtime that is the difference between eleven bounded probes (~22.1 s —
        the figure audit defect D4 measured) and two (~4.0 s), and it is the
        reason this is built here rather than assembled in the route: the probe
        budget is a property of the read, not of the HTTP layer.

        The snapshot is created and dropped inside this call. Nothing is
        remembered across requests, so a model pulled later is still discovered
        by the next one, and two concurrent reads each hold their own.

        Sequential on purpose: the snapshot is single-owner and not thread-safe,
        and after deduplication there is nothing left for concurrency to win —
        the two remaining probes are inherently serial against one socket.
        """
        probes = ModelProbeSnapshot()
        hardware = await asyncio.to_thread(self.model_manager.monitor.headroom_report)
        health = await asyncio.to_thread(self.model_manager.health, snapshot=probes)
        selections = await asyncio.to_thread(self._model_routing_report, snapshot=probes)
        return {
            **self.models_status(),
            "runtime": health,
            "hardware": hardware,
            "selection": selections,
        }

    async def load_model(self, model: str) -> dict[str, Any]:
        """Load one model, freeing room FIRST when the measurement requires it.

        One place requests a load, so the memory rule lives here rather than in
        every caller: another model being resident is a reason to unload it,
        never a reason to hold both.
        """
        name = model.strip()
        if not name:
            raise ValueError("A model name is required.")
        # Phase 7: route a load through the MANAGER, so an explicit request gets
        # the same measured, verified treatment as an automatic one — the
        # registry supplies the profile whose footprint the fit check uses, room
        # is made when the measurement says so, and the runtime is asked
        # afterwards whether the model is really there. Without this the endpoint
        # and the automatic path would be two policies over one machine.
        with self.intelligence.telemetry.stage("model_load"):
            outcome = await asyncio.to_thread(self.model_manager.load, name)
        await self._announce(
            EventType.MODEL_LOADED.value,
            model=outcome.model,
            loaded=outcome.loaded,
            verified=outcome.verified,
            evicted=list(outcome.evicted),
            reason=outcome.reason,
        )
        steps = [dict(step) for step in outcome.steps]
        # The response keeps the shape callers already read and adds the
        # manager's record of the six steps, so a refusal can be explained with
        # the measurements behind it rather than a single sentence.
        return {
            "model": outcome.model,
            "loaded": outcome.loaded,
            "evicted": list(outcome.evicted),
            "reason": outcome.reason,
            "available_memory_bytes": outcome.available_memory_bytes,
            "fits_after_evict": next(
                (step.get("fits") for step in steps if step.get("step") == "estimate"),
                None,
            ),
            "verified": outcome.verified,
            "refused": outcome.refused,
            "manager": outcome.to_dict(),
        }

    async def unload_model(self, model: str = "") -> dict[str, Any]:
        """Release one model, or every resident model when none is named.

        "Free the RAM" has to be one call: unloading a model that is not named
        is the actual intent when someone asks for memory back.
        """
        # Through the MANAGER for the same reason a load is: it is the layer that
        # knows which models a task is currently using, so it is the layer that
        # can refuse to pull one out from under a running task. The lifecycle
        # layer below would unload whatever it was handed.
        name = model.strip()
        released = await asyncio.to_thread(self.model_manager.unload, name)
        for released_model in released or ():
            await self._announce(EventType.MODEL_UNLOADED.value, model=released_model)
        if name:
            return {"unloaded": bool(released), "models": list(released)}
        return {"unloaded": True, "models": list(released)}

    def _tool_for_intent(self, intent: IntentName) -> str:
        """The tool an intent would reach, or "" when none is registered.

        The catalog is the single source: the NLU records the tool it resolved,
        and the decision layer names the same one, so "what would run" cannot
        disagree between the readout and the routing.
        """
        tools = self.intelligence.catalog.tools_for(intent)
        return tools[0] if tools else ""

    def _decision_environment(self) -> DecisionEnvironment:
        """What this machine can actually route TO, described to the decision layer.

        The decision engine never reaches into the application to ask "is a model
        configured?" — a decision made against assumed hardware is how a request
        ends up queued behind a model that was never installed. The application
        describes its providers here instead, and the engine stays a pure
        function of what it was told.

        Deliberately cheap and side-effect free: this runs on EVERY understood
        request, so it reads configuration the providers already hold and probes
        nothing. Resident-model state changes on its own schedule and belongs to
        the Model Manager's status surface, not to a per-request decision.
        """
        cloud = self.cloud_llm_status()
        vision = self.vision_llm_status()
        # A local model can be configured AND a cloud key saved: the mode decides
        # which one answers, so both are reported and the mode travels with them.
        local_model = self.brain.model_name if self.brain.model_configured else ""
        return DecisionEnvironment(
            local_model=local_model,
            cloud_model=str(cloud.get("model", "") or ""),
            cloud_configured=bool(cloud.get("configured")),
            vision_model=str(vision.get("model", "") or ""),
            vision_available=bool(vision.get("configured")),
            mode=str(getattr(self.brain, "mode", "auto")),
        )

    async def handle_request(self, text: str, *, image: str = "") -> ApplicationResponse:
        """Route a natural-language request through the available subsystems.

        The Global Intelligence Layer understands first (normalization, typo
        tolerance, references, multi-intent decomposition) and picks the
        capability handler; the brain still runs that handler and shapes the
        response, so task records, conversation memory, and the response
        envelope stay identical to the legacy flow. Only what the GIL leaves
        unresolved reaches the legacy `brain.decide` classifier.

        ``image`` is a picture that travelled WITH the request — a file path a
        client attached, not a screen to capture. Its presence is a fact the
        understanding layer is told rather than left to infer from the wording,
        so *"what is this?"* arrives needing eyes while *"what is this?"* with
        nothing attached is read as the plain question it is. The vision
        handler then reads THAT image instead of taking a screenshot.
        """
        # Phase 27: a correction at the start of a request is feedback about the
        # PREVIOUS one, so it is applied before this request is understood.
        self._detect_learning_correction(text)
        try:
            personal_context = await self.personal_memory.context_for(
                text, access=KnowledgeAccess.user(), budget_tokens=300
            )
        except Exception:
            # Memory is an input, not a prerequisite. An unavailable/corrupt
            # memory store must not turn an otherwise answerable request into a
            # crash; the brain proceeds with no personal context and records no
            # false memory success.
            personal_context = KnowledgeContext("")
        learning_started = time.perf_counter()
        self._continual_suggestion = (
            self.continual.recommend(text).to_dict()
            if self.continual.enabled and self.config.continual.capture_requests
            else {}
        )
        await self.memory.remember(
            MemoryNamespace.CONVERSATION,
            f"request-{len((await self.memory.retrieve(MemoryNamespace.CONVERSATION, '', limit=100)))}",
            {"text": text}, text=text, importance=0.2,
        )
        attached = str(image or "").strip()
        request = BrainRequest(
            text=text,
            context={
                **self.status(),
                **({"image": attached} if attached else {}),
                **(
                    {"personal_knowledge_context": personal_context.text}
                    if personal_context.text
                    else {}
                ),
                # The memory handler reuses this already-bounded retrieval
                # instead of issuing a second personal-memory query in the same
                # request. The value is internal data, never serialized.
                "personal_knowledge_hits": personal_context.hits,
            },
        )
        task = self.tasks.create(text, kind="ask")
        self.tasks.update(task.id, TaskRecordStatus.RUNNING, progress=0.1)
        # Phase 9.1: the request's own id is the correlation id every event it
        # causes carries, so one thread of work can be followed end to end
        # ("the intent, the decision about it, the tool it ran") in the history.
        correlation = task.id
        # Everything this request goes on to do is correlated as ITS work.
        _CURRENT_REQUEST.set(correlation)
        await self._announce(
            EventType.TASK_STARTED.value,
            correlation_id=correlation,
            task_id=task.id,
            kind="ask",
        )
        # Phase 7 telemetry: ONE trace per request, opened before understanding
        # and closed after the response is shaped. RAM is sampled at both ends by
        # the caller (this layer owns the monitor), so what a request cost in
        # memory is a measured fact rather than an average of samples that were
        # taken for another purpose.
        trace = self.intelligence.telemetry.begin_request(
            ram_before=self.model_manager.monitor.available_ram_bytes()
        )

        # GLOBAL INPUT INTELLIGENCE: choose the capability from meaning, not
        # exact phrasing (normalization, typo tolerance, references,
        # multi-intent). Fallback: the legacy brain classifier.
        with self.intelligence.telemetry.stage("nlu"):
            understood = await self.intelligence.understand_async(text, has_image=bool(attached))
        await self._announce(
            EventType.INTENT_DETECTED.value,
            correlation_id=correlation,
            intent=understood.intent.intent.value,
            strategy=understood.strategy,
            confidence=understood.intent.confidence,
            has_image=bool(attached),
        )
        await self._announce(
            EventType.CONTEXT_RESOLVED.value,
            correlation_id=correlation,
            strategy=understood.strategy,
            intent=understood.intent.intent.value,
        )
        # DECISION ENGINE: given what was understood, decide what to DO with it —
        # a deterministic capability, a subsystem handler, the planner, the
        # agentic loop, the vision pipeline, a language model, or one clarifying
        # question — and what that therefore needs. Deterministic and offline by
        # default, and it executes NOTHING: the approval layer still gates every
        # action, and an external provider can only ever advise a route.
        decision_started = time.perf_counter()
        with self.intelligence.telemetry.stage("decision"):
            decision_layer = await self.decision.decide_async(
                understood.intent,
                context=self.intelligence.context,
                environment=self._decision_environment(),
                strategy=understood.strategy,
            )
        # Phase 14.6: estimate what this request will cost and attach the
        # estimate to the decision it was made about — the routing layers may
        # PREFER a cheaper path, but nothing here can refuse a request, and the
        # audit trail already stores the decision this rides on.
        try:
            estimate = self.cost_estimator.estimate(text)
            decision_layer = decision_layer.with_(
                metadata={**decision_layer.metadata, "cost_estimate": estimate.to_dict()}
            )
        except Exception:  # an estimate must never break a request
            pass
        await self._announce(
            EventType.DECISION_CREATED.value,
            correlation_id=correlation,
            route=decision_layer.route.value,
            decision_type=decision_layer.decision_type.value,
            capability=decision_layer.selected_capability,
            model=decision_layer.selected_model,
            requires_planning=decision_layer.requires_planning,
            requires_confirmation=decision_layer.requires_confirmation,
        )
        self.intelligence.telemetry.record_decision(
            route=decision_layer.route.value,
            decision_type=decision_layer.decision_type.value,
            capability=decision_layer.selected_capability,
            model=decision_layer.selected_model,
            provider=decision_layer.provider,
            reason_code=decision_layer.reason_code.value,
            fallback=bool(decision_layer.metadata.get("provider_fallback")),
            requires_planning=decision_layer.requires_planning,
            requires_confirmation=decision_layer.requires_confirmation,
            latency_ms=(time.perf_counter() - decision_started) * 1000.0,
            request_id=request_id_for(understood.intent.id),
        )
        gil_intent = understood.intent.intent if understood.strategy != "clarification" else None
        handler_key = self._GIL_ROUTES.get(gil_intent) if gil_intent is not None else None
        # The decision layer is authoritative on the EXECUTOR, not only on the
        # route. Two cases where the intent alone cannot name one:
        #   * an intent the routing table does not list at all. No entry means
        #     "no subsystem claims this intent", which is NOT the same as "this
        #     request has no executor" — the decision may have chosen the planner
        #     precisely because the reading decomposed into several clauses;
        #   * an image that must be LOOKED AT: its route is `vision`, and asking a
        #     question cannot answer a question about a picture.
        # Handling neither here is what silently dropped the second and third
        # clause of a multi-clause request: the decision said "plan these three
        # steps" and the handler lookup said "unknown", so the request became
        # whatever the legacy classifier guessed from its FIRST clause.
        decided_handler = str(getattr(decision_layer, "handler", "") or "")
        # ...UNLESS the decision is simply "the model will handle this". Rule 3's
        # bare reasoning fallback says no subsystem claims the reading and language
        # handling should take it, which is exactly the case the assistant's own
        # classifier knows more about than the word "chat" does — so it keeps the
        # legacy path rather than being funnelled into a chat reply.
        bare_reasoning_fallback = (
            decision_layer.decision_type is DecisionType.REASONING
            and decided_handler == "chat"
        )
        if (
            handler_key is None
            and not bare_reasoning_fallback
            and decided_handler in self._GIL_HANDLER_KEYS
        ):
            handler_key = decided_handler
        if decision_layer.route is DecisionRoute.VISION and handler_key != "vision":
            handler_key = "vision"
        # A decision that says the request must be SEQUENCED cannot be carried out
        # by a handler that does one thing. The reader decomposed the sentence into
        # several actions and the planner is the layer that orders them — so when
        # the executor the layers landed on cannot sequence (chat answers, explore
        # researches: one step each) and the decision says the work needs planning,
        # the planning handler takes it. This is the third of the specification's
        # example flows: *"find the project, run the tests and explain why they
        # fail"* is three actions, and answering it with a chat reply performs one
        # of them and silently drops the other two.
        #
        # Narrow on purpose: ONE action with a sequencing requirement (a single
        # composite browser command, a plain question the assessment called hard)
        # keeps the executor it has — those handlers either sequence internally or
        # do not need to, and re-routing them would be churn.
        if (
            decision_layer.requires_planning
            and len(tuple(getattr(decision_layer, "actions", ()) or ())) > 1
            and handler_key not in SEQUENCING_HANDLERS
        ):
            handler_key = "plan"
        brain_intent = self._GIL_HANDLER_KEYS.get(handler_key) if handler_key is not None else None
        if brain_intent is not None:
            decision = BrainDecision(
                intent=brain_intent,
                reason=f"global-intelligence:{understood.strategy}",
                confidence=understood.intent.confidence,
            )
            # A chat-classified request that is really a research question
            # ("what is X", "compare A and B" — with no canned local answer)
            # goes to the SAME research pipeline as the Explore tab, so Chat
            # answers with a sourced report AND the UI receives explore.progress
            # events: live research stages replace the static scan-line. The
            # gate is the brain's own classifier, so both paths agree.
            if decision.intent is BrainIntent.CHAT:
                lower = text.strip().lower()
                if looks_like_research_question(lower) and scratchable_intent(lower) is None:
                    decision = BrainDecision(
                        intent=BrainIntent.EXPLORE,
                        reason="global-intelligence:research_question",
                        confidence=decision.confidence,
                    )
        else:
            decision = self.brain.decide(request)

        # Handlers receive the STRUCTURED understanding alongside the raw text,
        # so no capability has to re-parse the sentence to know what was asked —
        # and the DECISION beside it, so the planner and the agent loop execute
        # what was decided (which executor, which tool, whether sequencing is
        # required) instead of re-deriving it from the words.
        understanding = understood.intent
        request = BrainRequest(
            text=text,
            context={
                **request.context,
                "nlu": understanding.to_dict(),
                "decision": decision_layer.to_dict(),
            },
        )
        handler = self._HANDLERS.get(decision.intent)
        # NF-12: a request that NAMES a catalog game is answered by the game
        # library — a status question from its row, a launch request as an
        # approval-gated PLAN. The name gate is what keeps every other "open X"
        # (calculator, Chrome, the settings) on the desktop path it already had.
        game_here_kind, _game_here_name = self._game_request_here(text)
        # Whether the request was actually CARRIED OUT is known here, not in the
        # understanding layer, so the outcome is reported against the same
        # request id. An exception is re-raised unchanged: recording a failure
        # must not swallow it.
        try:
            if game_here_kind:
                route, payload = await self._handle_game_request(request, text)
            elif handler:
                route, payload = await handler(self, request, text)
            else:
                route, payload = await self._handle_agent(request, text)
        except Exception as exc:
            self.intelligence.telemetry.record_outcome(
                request_id=request_id_for(understanding.id),
                success=False,
                detail=type(exc).__name__,
            )
            # A request that FAILED was still a request: measuring only the
            # happy path is how a latency average ends up describing the one
            # case nobody complains about.
            self._record_request(
                trace,
                decision_layer=decision_layer,
                understanding=understanding,
                success=False,
                task_id=correlation,
                text=text,
                route=decision.intent.value,
            )
            await self._announce(
                EventType.TASK_FAILED.value,
                correlation_id=correlation,
                task_id=task.id,
                error=type(exc).__name__,
                route=decision.intent.value,
            )
            raise
        self.intelligence.telemetry.record_outcome(
            request_id=request_id_for(understanding.id), success=True
        )

        # The request-understanding block travels with every response: safe
        # operational metadata only (what understood it, the intent, the
        # confidence, the cost) — never chain-of-thought or model reasoning.
        with self.intelligence.telemetry.stage("response"):
            payload = {
                **payload,
                "nlu": _nlu_payload(
                    understanding, understood, decision, self.brain, decision_layer
                ),
            }
            response = await self.brain.shape_response(request, decision, payload)
        # Phase 27: a suggestion is ADVISORY and travels beside the answer with
        # its evidence ids and confidence. It is never rewritten into the answer.
        if self._continual_suggestion and self._continual_suggestion.get("source") != "none":
            payload = {**payload, "continual_learning": dict(self._continual_suggestion)}
        self.tasks.update(task.id, TaskRecordStatus.COMPLETED, progress=1.0, result=response.to_dict())
        await self._announce(
            EventType.TASK_COMPLETED.value,
            correlation_id=correlation,
            task_id=task.id,
            route=route or decision.intent.value,
        )
        # Record the turn in the SHARED transcript so every client renders the
        # same thread (the UI used to keep its own per-browser copy).
        self.chat_transcript.append("user", text)
        self.chat_transcript.append(
            "assistant",
            response.summary,
            route=route or decision.intent.value,
        )
        # Downstream resolution ("open it", "do the same thing") needs this
        # history; remember only when the GIL actually understood the input.
        if gil_intent is not None:
            self.intelligence.context.remember_intent(understood.intent.to_dict())
            self.intelligence.context.remember_utterance(understood.intent.normalized_input)
        self._record_request(
            trace,
            decision_layer=decision_layer,
            understanding=understanding,
            success=True,
            task_id=correlation,
            text=text,
            route=route or decision.intent.value,
            payload=payload,
        )
        # Phase 27: capture AFTER the response is shaped, so a learning defect
        # can cost evidence but never the request that produced it.
        if self.continual.enabled and self.config.continual.capture_requests:
            try:
                self._capture_request_learning(
                    text=text,
                    route=route or decision.intent.value,
                    intent=decision.intent.value,
                    payload=payload,
                    elapsed_ms=(time.perf_counter() - learning_started) * 1000.0,
                    correlation=correlation,
                )
            except Exception:
                pass
        return ApplicationResponse(route, decision.intent.value, response.summary, payload)

    def _record_request(
        self,
        trace: Any,
        *,
        decision_layer: Decision,
        understanding: Any,
        success: bool,
        task_id: str = "",
        text: str = "",
        route: str = "",
        payload: Mapping[str, Any] | None = None,
    ) -> None:
        """Close a request trace and file the row.

        The row answers the specification's questions in one place: total
        latency, where the time went, which model and provider were SELECTED (by
        the decision engine, before any model ran), whether a model was needed
        at all, and how much RAM the request moved. No prompt, no answer, no
        reasoning — durations and identifiers only, because ``/status`` and
        ``/intelligence`` are reachable over HTTP.
        """
        route = decision_layer.route
        # "Fast" is not "answered without the decision engine": it is a request
        # carried out by the machine's own deterministic layers, which is what
        # keeps the model completely out of the loop.
        fast_path = route in {
            DecisionRoute.DIRECT_TOOL,
            DecisionRoute.SYSTEM_TOOLS,
            DecisionRoute.LOCAL_CAPABILITY,
        } and not bool(getattr(understanding, "used_model", False))
        try:
            row = self.intelligence.telemetry.end_request(
                trace,
                ram_after=self.model_manager.monitor.available_ram_bytes(),
                model=decision_layer.selected_model,
                provider=decision_layer.provider,
                fast_path=fast_path,
                success=success,
            )
        except Exception:  # pragma: no cover - telemetry must never break a request
            row = self.intelligence.telemetry.end_request(trace)
        # Phase 13.3: the same row the telemetry keeps also answers the audit
        # trail's questions about latency and memory, so the audit row is built
        # from it rather than measured a second time.
        self._record_audit(
            task_id=task_id,
            text=text,
            decision_layer=decision_layer,
            understanding=understanding,
            success=success,
            route=route,
            payload=payload,
            latency_ms=float((row or {}).get("total_ms") or 0.0),
            resources={
                "ram_before_bytes": (row or {}).get("ram_before_bytes"),
                "ram_after_bytes": (row or {}).get("ram_after_bytes"),
                "ram_delta_bytes": (row or {}).get("ram_delta_bytes"),
                "stages_ms": (row or {}).get("stages_ms", {}),
                "fast_path": bool((row or {}).get("fast_path", fast_path)),
            },
        )
        # Phase 15: the same measured row enriches the trajectory the recorder
        # is holding for this request. The lifecycle events cannot carry a
        # request's END-TO-END latency (they happen inside it), so the layer
        # that measures it hands it over rather than having the recorder guess;
        # an annotation never raises and never blocks, and a request whose
        # trajectory has already been written is updated in place.
        self._annotate_trajectory(
            task_id=task_id,
            text=text,
            route=route,
            decision_layer=decision_layer,
            row=row if isinstance(row, Mapping) else {},
            fast_path=fast_path,
        )

    def _annotate_trajectory(
        self,
        *,
        task_id: str,
        text: str,
        route: str,
        decision_layer: Decision,
        row: Mapping[str, Any],
        fast_path: bool,
    ) -> None:
        """Hand the measured figures to the recorder. Failure is a no-op.

        Only MEASURED values travel: a key whose reading is ``None`` is left
        out rather than written as a zero, because "not measured" and "measured
        at nothing" are different facts (the rule the whole evaluation layer
        follows).
        """
        try:
            latency: dict[str, Any] = {"stages_ms": dict(row.get("stages_ms") or {})}
            if row.get("total_ms") is not None:
                latency["total_ms"] = row.get("total_ms")
            resources = {
                key: row.get(key)
                for key in ("ram_before_bytes", "ram_after_bytes", "ram_delta_bytes")
                if row.get(key) is not None
            }
            model = {
                key: value
                for key, value in (
                    ("model", decision_layer.selected_model),
                    ("provider", decision_layer.provider),
                )
                if value
            }
            self.evaluation.recorder.annotate(
                task_id or _CURRENT_REQUEST.get(),
                user_request=text,
                latency_metrics=latency,
                resource_usage=resources,
                model_information=model,
                metadata={"fast_path": bool(fast_path), "route": route},
            )
        except Exception:  # pragma: no cover - recording never fails a request
            return


    # ── Intent handlers ──────────────────────────────────

    async def _handle_clarify(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        return "brain", {"message": "Please provide a little more detail."}

    async def _handle_chat(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        """Answer with the configured model, with its residency policy applied.

        Phase 7 brackets the call: the local chat model is the one the manager
        reports as ACTIVE, so it is recorded as IN USE for the duration — which is
        what stops an eviction (a vision request making room for a VLM) from
        unloading the weights underneath an answer that is still being written —
        and the keep-alive policy decides what happens the moment it finishes.
        Model-free answers (the scratch path, a machine with no model configured)
        take no activity at all rather than a fake one.
        """
        model = self.brain.model_name if self.brain.model_configured else ""
        if model:
            self.model_manager.begin_activity(model)
        try:
            response = await self.brain.chat(request)
        finally:
            if model:
                self.model_manager.release_after_use(model)
            self._record_model_timings("chat", self.brain.completion_provider)
        return "chat", response.payload

    # ── Phase 7: model residency on the request path ────────────────────

    def _vision_pipeline_model(self) -> str:
        """The LOCAL model the vision pipeline will call, or "".

        Read from the wired provider rather than from configuration, because the
        provider is what will actually be called: a cloud preset, the null
        provider and a test double all report a name that is not a local
        runtime's to load, and only the local Ollama backend is.
        """
        provider = self.vision_manager.provider
        if str(getattr(provider, "name", "")) != "llm:ollama":
            return ""
        return str(getattr(provider, "model", "") or "")

    async def _acquire_vision_model(self, model: str) -> ModelLoadOutcome | None:
        """Make room for the vision model BEFORE it is used, or ``None``.

        The specification's own switching example, on the automatic path: the
        chat model is resident, a screenshot needs a VLM, so the manager measures,
        unloads what it may, loads the vision model and verifies it. Only for a
        local runtime this layer can actually drive — a cloud provider is loaded
        by someone else and a model the runtime has never heard of is not
        something the manager can make room for. Never raises: a resource
        decision must not be the reason a request fails.
        """
        if not model:
            return None
        try:
            return await asyncio.to_thread(self.model_manager.acquire, model)
        except Exception:  # pragma: no cover - acquire is already defensive
            return None

    async def _release_model(self, model: str) -> None:
        """Apply the keep-alive policy to a model whose use has finished."""
        try:
            await asyncio.to_thread(self.model_manager.release_after_use, model)
        except Exception:  # pragma: no cover - a release must never throw
            return

    def _record_model_timings(
        self, reason: str, provider: object | None
    ) -> dict[str, float]:
        """File the model's OWN timing breakdown for the call that just finished.

        Phase 7's telemetry asks for first-token latency and generation rate, and
        until now they were recorded only when the NLU gave up and escalated — so
        the two figures described one path out of several and the model that
        answered most requests reported nothing. The breakdown lives on the
        provider that made the call, so it is read from there and filed under the
        reason that produced it. Silence records nothing rather than a zero, and
        a provider without measurements costs the request nothing.
        """
        measured = getattr(provider, "last_timings", None)
        if not isinstance(measured, dict) or not measured:
            return {}
        try:
            return self.intelligence.telemetry.record_model_timings(
                reason=reason, timings=measured
            )
        except Exception:  # pragma: no cover - telemetry must never break a request
            return {}

    async def _handle_explore(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        report = await self.explore.research(
            ExploreRequest(text, include_videos=self.settings.settings.include_videos_in_explore, max_sources=4, max_videos=3)
        )
        payload = report.to_dict()
        # Research answers join the conversation, so a follow-up in Chat has
        # the same context as one asked straight after a chat answer.
        self.brain.conversation.add_assistant_message(
            str(payload.get("answer") or payload.get("overview") or ""),
            metadata={"intent": "explore", "mode": "research"},
        )
        self.brain.conversation.add_turn(
            text, str(payload.get("answer") or payload.get("overview") or ""), intent="explore"
        )
        return "explore", payload

    async def _handle_plan(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        plan = self.plan_for(text, decision=request.context.get("decision"))
        payload: dict[str, Any] = {"plan": plan.to_dict()}
        # Phase 4 + 5: the plan runs with the DECISION and the SELECTION beside
        # it, so a client can show which tool a step would reach and whether the
        # decision asked for sequencing or confirmation — without the planner
        # re-reading the sentence to work either out.
        decision = request.context.get("decision")
        if isinstance(decision, dict):
            payload["decision"] = decision
        understanding = request.context.get("nlu")
        if isinstance(understanding, dict):
            payload["selection"] = self._selection_for(request, understanding)
        # Phase 5: the tools that FIT this goal, discovered rather than dumped.
        # Reported beside the plan so the choice a step made can be checked
        # against what the tool layer thought the request was about — discovery
        # informs, it never rewrites a step's tool, because a tool that merely
        # looks related is not one that was asked for.
        payload["tools"] = self.discover_tools(text, limit=3)
        # Phase 6: when an image has ALREADY been read this turn, the plan is
        # compiled with what was seen beside it, so a step about "that error"
        # resolves against structured evidence (the error lines, the elements)
        # rather than against a summary the planner would have to re-read. The
        # result is evidence, never an instruction: it cannot add a step.
        vision_evidence = self.vision_evidence()
        if vision_evidence:
            payload["vision"] = vision_evidence
        if not plan.needs_clarification:
            workflow = await self.workflow_executor.execute(plan)
            payload["workflow"] = workflow.to_dict()
            # The plan's own state, published with it: a caller can see per-step
            # status, what was verified, and what was left unconfirmed.
            payload["state"] = workflow.state()
        return "planning", payload

    # ── Phase 6: the vision pipeline, end to end ────────────────────────

    async def analyze_image(
        self,
        source: str,
        *,
        question: str = "",
        target: str = "",
        task: VisionTaskKind | None = None,
        prefer_ocr: bool | None = None,
        allow_vlm: bool = True,
    ) -> VisionResult:
        """Read one image and return a STRUCTURED result — the pipeline's door.

        This is the entry point every visual request goes through, whatever the
        caller: the request path, the API, a test. It picks the task from the
        question when the caller did not ("read the text" is OCR, "where is the
        login button" is a locate), delegates to the manager, and records the
        result so a later step can plan against what was seen.

        The result is stored BEFORE it is returned, so a caller that raises on
        the way out has still left the pipeline's own memory consistent.
        """
        asked = " ".join(str(question or "").split())
        request = VisionRequest(
            source=source,
            question=asked,
            task=task or task_for_question(asked, target=target),
            target=" ".join(str(target or "").split()),
            prefer_ocr=self.vision_manager.prefer_ocr if prefer_ocr is None else prefer_ocr,
            allow_vlm=allow_vlm,
        )
        result = await self.vision_manager.analyze(request)
        self._last_vision_result = result
        return result

    @property
    def last_vision_result(self) -> VisionResult | None:
        """The most recent structured result, for the planner and the status surface."""
        return self._last_vision_result

    def vision_evidence(self) -> dict[str, Any]:
        """The last result as data, or nothing when no image has been read.

        Nothing is a real answer: an empty shape would let a planner believe an
        image was seen when none was.
        """
        result = self._last_vision_result
        return result.to_dict() if result is not None else {}

    # ── Phase 21: the perception engine's two seams ──────────────────────

    def _perception_event(self, event_type: str, payload: Mapping[str, Any]) -> None:
        """Relay one perception event onto the application's ONE event bus.

        The engine announces through an injected seam and never looks the bus up
        itself, and this is that seam: the type is translated into the build's
        vocabulary and published with ``_announce_soon``, so a payload that does
        not match its type's declared fields is caught where the mistake is.
        An unknown type is dropped rather than guessed at — silence is honest,
        inventing an event type is not.
        """
        try:
            type_ = EventType(event_type)
        except ValueError:  # a vocabulary this build does not have
            return
        self._announce_soon(type_, **payload)

    # ── Phase 22: the world model's builder and its one seam ────────────

    def _build_world_model(self) -> WorldModelEngine:
        """The world model, wired to the collaborators this application owns.

        Every collaborator is the one the rest of the build already uses: the
        shared JSON state store for persistence, the shared governor for any
        model-backed prediction, and the shared event bus (through
        ``_world_event``). Prediction is wired to the RULE provider only when a
        deployment asks for it, and to nothing otherwise — an installation that
        has not asked for projections gets the honest ``MODEL_UNAVAILABLE``.

        A disabled section returns an engine with NO repository, so the status
        surface says "no world store is configured" and nothing is written: the
        switch means "do not remember across restarts", not "do not work".
        """
        settings = self.config.world
        policy = EstimationPolicy.from_mapping(settings.to_mapping())
        retention = WorldRetentionPolicy.from_mapping(settings.to_mapping())
        repository = (
            JsonWorldRepository(self.state_store)
            if self.state_store is not None and settings.enabled
            else None
        )
        provider = RuleProjectionProvider() if settings.rule_projection else NoPredictionProvider()
        prediction = PredictionService(
            provider=provider,
            gate=PerceptionResourceGate(
                governor=self.governor,
                monitor=self.hardware_monitor,
                model_manager=self.model_manager,
                profile=self.config.perception.profile,
            ),
        )
        engine = WorldModelEngine(
            world_id=settings.world_id,
            observer=self._world_event,
            policy=policy,
            retention=retention,
            repository=repository,
            gate=None,
            prediction=prediction,
            autosave=False,
        )
        # Boot restore, reported and never raised: a corrupt or absent store
        # leaves an empty world, which is the same state a first run has. An
        # autosave-after-every-ingest would make the cheap path pay a disk write,
        # so persistence happens on ``persist()`` (shutdown and explicit saves).
        if settings.enabled and repository is not None:
            engine.restore()
        return engine

    # ── Phase 23: the interactive-learning builder and its one seam ─────

    def _build_interactive_learning(self) -> InteractiveLearningManager:
        """The learning manager, wired to the collaborators this application owns.

        Every collaborator is one the rest of the build already uses: the shared
        JSON state store for persistence (one key per objective), the shared event
        bus (through ``_learning_event``), and the shared permission/risk layer for
        real actions — passed to the safety gate, which refuses a real action when
        no permission layer is wired rather than assuming one.

        The read-only world environment is registered only when the world model is
        enabled AND has a store: an environment that could act on the world would be
        the thing the phase forbids, so this one exposes no action at all.

        A disabled section returns a manager with NO environments registered, so
        every objective is refused with a reason instead of a surface that silently
        pretends to learn.
        """
        settings = self.config.learning
        self._learning_restore_report: dict[str, Any] = {}
        if not settings.enabled:
            return InteractiveLearningManager(
                environments=EnvironmentRegistry(),
                observer=self._learning_event,
                policy=LearningPolicy.from_mapping(settings.to_mapping()),
            )
        registry = (
            builtin_environments()
            if settings.register_builtin_environments
            else EnvironmentRegistry()
        )
        if settings.world_environment and self.world is not None:
            registry.register(
                WorldStateEnvironment(
                    lambda: _world_learning_view(self.world),
                    environment_id="world.readonly",
                    scope=self.config.world.world_id,
                )
            )
        repository = (
            JsonLearningRepository(self.state_store)
            if self.state_store is not None and settings.persist
            else None
        )
        manager = InteractiveLearningManager(
            environments=registry,
            repository=repository,
            policy=LearningPolicy.from_mapping(settings.to_mapping()),
            gate=SafetyGate(
                policy=LearningPolicy.from_mapping(settings.to_mapping()),
                permissions=self.risk,
            ),
            matching=MatchingPolicy.from_mapping(settings.to_mapping()),
            support_threshold=settings.support_threshold,
            contradiction_threshold=settings.contradiction_threshold,
            observer=self._learning_event,
        )
        if repository is not None:
            # Boot restore, reported and never raised: a corrupt or absent store is
            # the same state a first run has, and an experiment that was in flight
            # when the process stopped is marked INTERRUPTED rather than completed.
            self._learning_restore_report = manager.restore()
        return manager

    def _learning_event(self, event_type: str, payload: Mapping[str, Any]) -> None:
        """Relay one learning event onto the application's ONE event bus.

        The manager announces through an injected seam, and this is that seam. An
        unknown type is dropped rather than guessed at — silence is honest,
        inventing an event type is not.
        """
        try:
            type_ = EventType(event_type)
        except ValueError:  # a vocabulary this build does not have
            return
        fields = dict(payload)
        correlation = str(fields.pop("correlation_id", "") or "")
        self._announce_soon(type_, correlation_id=correlation, **fields)

    # ── Phase 27: continual learning and self-improvement ────────────────
    #
    # Everything below is a thin door onto ``self.continual``. The engine owns
    # the lifecycle; this layer validates what a caller can get wrong (a blank
    # goal, an unknown id, a promotion without validation) and returns records
    # the engine produced. Nothing here plans, executes or edits code.

    _CONTINUAL_CORRECTION_MARKERS = (
        "no,", "no ", "that's wrong", "thats wrong", "that is wrong",
        "wrong", "incorrect", "i meant", "not that", "instead",
        "you typed", "that was wrong",
    )

    def _build_continual_learning(self) -> ContinualLearningEngine:
        settings = self.config.continual
        store: Any = InMemoryContinualLearningStore()
        if self.state_store is not None and settings.persist:
            store = JsonContinualLearningStore(self.state_store)
        engine = ContinualLearningEngine(
            store=store,
            enabled=settings.enabled,
            persist=settings.persist,
            max_experiences=settings.max_experiences,
            min_support=settings.min_support,
            min_confidence=settings.min_confidence,
            auto_learn=settings.auto_learn,
            auto_promote=settings.auto_promote,
            auto_rollback=settings.auto_rollback,
            retention_days=settings.retention_days,
            observer=self._continual_event,
        )
        self._continual_restore_report: dict[str, Any] = {}
        if settings.enabled and settings.persist:
            self._continual_restore_report = engine.restore()
        return engine

    # --- Multi-agent collaboration (Phase 28) ---

    def _build_collaboration(self) -> CollaborationEngine:
        """Build the collaboration engine over the agents this application owns.

        The engine is deliberately given the existing registry, the app-wide
        event bus and the Phase 27 learning engine. It gets no permission table
        of its own and no executor: a subtask reaches a tool only through its
        agent's ordinary SpecialistPipeline.
        """
        settings = self.config.collaboration
        policy = CollaborationPolicy(
            enabled=settings.enabled,
            persist=settings.persist,
            capture_learning=settings.capture_learning,
            max_concurrency=settings.max_concurrency,
            max_subtasks=settings.max_subtasks,
            max_tasks=settings.max_tasks,
            max_retries=settings.max_retries,
            default_timeout_seconds=settings.default_timeout_seconds,
            rate_limit_backoff_seconds=settings.rate_limit_backoff_seconds,
            rate_limit_backoff_max_seconds=settings.rate_limit_backoff_max_seconds,
            token_budget=settings.token_budget,
            hardware_aware=settings.hardware_aware,
            sequential_fallback=settings.sequential_fallback,
        )
        engine = CollaborationEngine(
            self.agent_registry,
            policy=policy,
            event_bus=self.event_bus,
            store=self.state_store if settings.persist else None,
            learning=self.continual,
            authorize_pipeline=lambda: self._build_specialist_pipeline(authorize=True),
            provider_getter=lambda: self.brain.completion_provider,
            hardware_governor=self.governor,
            source="application",
            model_assigner=self._agent_model_assignment,
        )
        self._collaboration_restore_report: dict[str, Any] = {}
        if settings.enabled and settings.persist:
            self._collaboration_restore_report = engine.restore()
        return engine

    def collaboration_status(self) -> dict[str, Any]:
        return {
            **dict(self.collaboration.status()),
            "restored": dict(getattr(self, "_collaboration_restore_report", {})),
        }

    def collaboration_overview(self) -> dict[str, Any]:
        return dict(self.collaboration.overview())

    def collaboration_plan(
        self,
        objective: str,
        *,
        context: Mapping[str, Any] | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        return self.collaboration.plan(
            objective, context=context, force=force
        ).to_dict()

    async def run_collaboration(
        self,
        objective: str,
        *,
        context: Mapping[str, Any] | None = None,
        authorize: bool = False,
        idempotency_key: str = "",
    ) -> dict[str, Any]:
        task = await self.collaboration.run(
            objective,
            context=context,
            authorize=authorize,
            idempotency_key=idempotency_key,
            source="api",
        )
        return task.to_dict()

    def collaboration_tasks(
        self, *, status: str = "", limit: int = 20, offset: int = 0
    ) -> dict[str, Any]:
        return self.collaboration.tasks(status=status, limit=limit, offset=offset)

    def collaboration_task(self, task_id: str) -> dict[str, Any]:
        return self.collaboration.task(task_id).to_dict()

    def cancel_collaboration(self, task_id: str) -> dict[str, Any]:
        return self.collaboration.cancel(task_id).to_dict()

    async def resume_collaboration(
        self, task_id: str, *, authorize: bool = False
    ) -> dict[str, Any]:
        return (
            await self.collaboration.resume(task_id, authorize=authorize)
        ).to_dict()

    def _continual_event(self, event_type: str, payload: Mapping[str, Any]) -> None:
        """Relay one learning event onto the application's ONE event bus."""
        names = {
            "learning.experience_recorded": EventType.CONTINUAL_EXPERIENCE_RECORDED,
            "learning.strategy_proposed": EventType.CONTINUAL_STRATEGY_PROPOSED,
            "learning.strategy_validated": EventType.CONTINUAL_STRATEGY_VALIDATED,
            "learning.strategy_promoted": EventType.CONTINUAL_STRATEGY_PROMOTED,
            "learning.strategy_rolled_back": EventType.CONTINUAL_STRATEGY_ROLLED_BACK,
            "learning.feedback_recorded": EventType.CONTINUAL_FEEDBACK_RECORDED,
        }
        type_ = names.get(str(event_type))
        if type_ is None:
            return
        fields = dict(payload)
        correlation = str(fields.pop("correlation_id", "") or "")
        self._announce_soon(type_, correlation_id=correlation, **fields)

    def _continual_task_kind(self, route: str) -> str:
        mapping = {
            "desktop_automation": "desktop.command",
            "browser_automation": "browser.command",
            "phone_control": "phone.command",
            "planning": "plan.workflow",
            "explore": "research.explore",
            "chat": "chat.answer",
            "memory": "knowledge.memory",
            "agent": "agent.task",
            "agentic": "agentic.task",
            "game_launch": "game.launch",
            "vision": "vision.analysis",
        }
        return mapping.get(str(route or ""), f"route.{route or 'unknown'}")

    def _continual_steps(
        self, payload: Mapping[str, Any]
    ) -> tuple[list[StepEvidence], dict[str, Any], list[str], int]:
        """Turn a handler payload into step evidence, without inventing any.

        Only executed results become completed/failed steps. A plan that was
        never executed has no results, so its actions are recorded as SKIPPED and
        the run cannot be classified as a success.
        """
        workflow = payload.get("workflow") if isinstance(payload, Mapping) else None
        actions: list[Any] = []
        if isinstance(workflow, Mapping) and isinstance(workflow.get("actions"), list):
            actions = list(workflow["actions"])
        elif isinstance(payload.get("actions"), list):
            actions = list(payload["actions"])
        results = payload.get("execution_results")
        if not isinstance(results, list):
            results = []
        by_id: dict[str, Mapping[str, Any]] = {}
        for result in results:
            if isinstance(result, Mapping):
                key = str(result.get("action_id") or result.get("id") or "")
                if key:
                    by_id[key] = result
        steps: list[StepEvidence] = []
        for index, action in enumerate(actions):
            if not isinstance(action, Mapping):
                continue
            action_id = str(action.get("id") or f"action-{index + 1}")
            result = by_id.get(action_id, {})
            status = str(
                result.get("status", "") or ("skipped" if not results else "unknown")
            ).strip().lower()
            if status not in {"completed", "failed", "skipped", "denied"}:
                status = "unknown"
            output = result.get("output")
            if not isinstance(output, Mapping):
                output = {}
            verified = result.get("verified", output.get("verified"))
            raw_attempts = result.get("attempts", output.get("attempts", 1))
            try:
                attempts = max(1, int(raw_attempts))
            except (TypeError, ValueError):
                attempts = 1
            try:
                duration_ms = max(0.0, float(result.get("duration_ms", output.get("duration_ms", 0.0)) or 0.0))
            except (TypeError, ValueError):
                duration_ms = 0.0
            steps.append(
                StepEvidence(
                    step_id=action_id,
                    kind=str(action.get("type", "") or ""),
                    target=str(action.get("target", "") or ""),
                    tool=str(action.get("tool", "") or ""),
                    status=status,
                    verified=verified if isinstance(verified, bool) else None,
                    error=str(result.get("error", "") or ""),
                    attempts=attempts,
                    duration_ms=duration_ms,
                )
            )
        retries = sum(max(0, step.attempts - 1) for step in steps)
        verification: dict[str, Any] = {}
        errors: list[str] = []
        if results:
            failed = [
                result
                for result in results
                if isinstance(result, Mapping)
                and str(result.get("status", "") or "").strip().lower()
                in {"failed", "error", "denied"}
            ]
            if failed:
                verification = {
                    "passed": False,
                    "status": "failed",
                    "source": "tool",
                    "reason": f"{len(failed)} executed action(s) failed",
                }
                errors = [
                    str(result.get("error", "") or "action failed") for result in failed
                ]
            elif steps and all(step.verified is True for step in steps):
                verification = {
                    "passed": True,
                    "status": "passed",
                    "source": "tool",
                    "reason": "every executed action was verified",
                }
        return steps, verification, errors, retries

    def _capture_request_learning(
        self,
        *,
        text: str,
        route: str,
        intent: str,
        payload: Mapping[str, Any],
        elapsed_ms: float,
        correlation: str,
    ) -> dict[str, Any]:
        steps, verification, errors, retries = self._continual_steps(payload)
        device = {
            "desktop_automation": "desktop",
            "browser_automation": "browser",
            "phone_control": "phone",
        }.get(str(route or ""), "local")
        evidence = self.continual.capture(
            text,
            task_kind=self._continual_task_kind(route),
            source="request",
            route=str(route or ""),
            intent=str(intent or ""),
            context={
                "device": device,
                "app": "",
                "brain_mode": str(getattr(self.brain, "mode", "") or ""),
            },
            steps=steps,
            verification=verification,
            errors=errors,
            latency_ms=elapsed_ms,
            retries=retries,
            correlation_id=correlation,
        )
        result = self.continual.record(evidence)
        self._last_learning = {
            "experience_id": evidence.experience_id,
            "goal": str(text)[:300],
            "task_kind": evidence.task_kind,
        }
        return result

    def _capture_execution_learning(
        self,
        *,
        command: str,
        device: str,
        payload: Mapping[str, Any],
        elapsed_ms: float,
        correlation: str,
    ) -> dict[str, Any]:
        """Record one REAL device execution, after it already ran.

        This is the path that makes learning about tasks rather than chat: a
        desktop/browser/phone workflow reaches this method with the results the
        controller produced. The evidence is captured from those results only,
        so an execution with no verifier is recorded honestly as partial or
        failed — never as a success because the response looked fine. A learning
        defect is contained here; the executed workflow has already returned to
        its caller.
        """
        if not (self.continual.enabled and self.config.continual.capture_requests):
            return {"recorded": False, "reason": "continual capture is disabled"}
        routes = {
            "desktop": "desktop_automation",
            "browser": "browser_automation",
            "phone": "phone_control",
        }
        route = routes.get(str(device or ""), "desktop_automation")
        steps, verification, errors, retries = self._continual_steps(payload)
        evidence = self.continual.capture(
            command,
            task_kind=self._continual_task_kind(route),
            source="execution",
            route=route,
            intent=route,
            context={
                "device": str(device or "desktop"),
                "app": "",
                "family": str(payload.get("family", "") or ""),
                "brain_mode": str(getattr(self.brain, "mode", "") or ""),
            },
            steps=steps,
            verification=verification,
            errors=errors,
            latency_ms=elapsed_ms,
            retries=retries,
            correlation_id=correlation,
        )
        result = self.continual.record(evidence)
        self._last_learning = {
            "experience_id": evidence.experience_id,
            "goal": str(command)[:300],
            "task_kind": evidence.task_kind,
        }
        return result

    def _capture_agentic_learning(
        self,
        payload: Mapping[str, Any],
        *,
        elapsed_ms: float,
    ) -> dict[str, Any]:
        """Record one completed agentic loop from its real state, not its prose.

        ``AgentTaskState`` carries the plan, executed actions and the verifier's
        per-step/final results. A step is completed only when its action
        returned AND its verifier did not fail; it is verified only when the
        verifier passed. An exhausted plan with successful actions but no final
        verification is therefore PARTIAL, never a fabricated success.
        """
        if not (self.continual.enabled and self.config.continual.capture_requests):
            return {"recorded": False, "reason": "continual capture is disabled"}
        goal = str(payload.get("goal", "") or "").strip()
        if not goal:
            return {"recorded": False, "reason": "the agentic run has no goal"}
        plan_by_id: dict[str, Mapping[str, Any]] = {}
        raw_plan = payload.get("plan")
        if isinstance(raw_plan, list):
            for entry in raw_plan:
                if isinstance(entry, Mapping):
                    plan_id = str(entry.get("id", "") or "")
                    if plan_id:
                        plan_by_id[plan_id] = entry
        verification_map = payload.get("verification")
        if not isinstance(verification_map, Mapping):
            verification_map = {}
        pass_states = {"pass", "passed", "verified", "ok", "succeeded", "true"}
        fail_states = {"fail", "failed", "error", "rejected", "false"}
        steps: list[StepEvidence] = []
        raw_actions = payload.get("actions")
        if isinstance(raw_actions, list):
            for index, action in enumerate(raw_actions):
                if not isinstance(action, Mapping):
                    continue
                step_id = str(action.get("step_id", "") or f"step-{index + 1}")
                plan_step = plan_by_id.get(step_id, {})
                check = verification_map.get(f"step:{step_id}")
                check_status = ""
                if isinstance(check, Mapping):
                    check_status = str(check.get("status", "") or "").strip().lower()
                success = bool(action.get("success"))
                status = "completed" if success else "failed"
                if check_status in fail_states:
                    status = "failed"
                verified = (
                    True
                    if check_status in pass_states
                    else False
                    if check_status in fail_states
                    else None
                )
                detail = str(action.get("detail", "") or "")
                steps.append(
                    StepEvidence(
                        step_id=step_id,
                        kind=str(
                            plan_step.get("kind", "")
                            or action.get("action", "")
                            or ""
                        ),
                        target=str(action.get("target", "") or ""),
                        tool=str(action.get("action", "") or ""),
                        status=status,
                        verified=verified,
                        error=detail if status == "failed" else "",
                        attempts=1,
                    )
                )
        final = verification_map.get("final")
        final_status = ""
        final_passed: bool | None = None
        final_reason = ""
        if isinstance(final, Mapping):
            final_status = str(final.get("status", "") or "").strip().lower()
            final_reason = str(final.get("reason", "") or "")
            raw_passed = final.get("passed")
            if isinstance(raw_passed, bool):
                final_passed = raw_passed
        verification: dict[str, Any] = {}
        if final_passed is True or final_status in pass_states:
            verification = {
                "passed": True,
                "status": final_status or "passed",
                "source": "agentic_verifier",
                "reason": final_reason or "the agentic verifier observed the expected result",
            }
        elif final_passed is False or final_status in fail_states:
            verification = {
                "passed": False,
                "status": final_status or "failed",
                "source": "agentic_verifier",
                "reason": final_reason or "the agentic verifier did not observe the expected result",
            }
        elif str(payload.get("status", "") or "").strip().lower() == "failed":
            verification = {
                "passed": False,
                "status": "failed",
                "source": "agentic_loop",
                "reason": "the agentic loop ended failed",
            }
        raw_errors = payload.get("errors")
        errors = (
            [str(item) for item in raw_errors if str(item).strip()]
            if isinstance(raw_errors, list)
            else []
        )
        raw_recoveries = payload.get("recoveries")
        recoveries: list[str] = []
        if isinstance(raw_recoveries, list):
            for item in raw_recoveries:
                text = ""
                if isinstance(item, Mapping):
                    text = str(
                        item.get("diagnosis", "")
                        or item.get("strategy_text", "")
                        or item.get("strategy", "")
                        or ""
                    )
                else:
                    text = str(item or "")
                if text.strip():
                    recoveries.append(text[:300])
        interpretation = payload.get("interpretation")
        required_tools: list[str] = []
        if isinstance(interpretation, Mapping):
            raw_tools = interpretation.get("required_tools")
            if isinstance(raw_tools, list):
                required_tools = [str(tool) for tool in raw_tools if str(tool).strip()]
        device = next(
            (name for name in ("browser", "desktop", "phone") if name in required_tools),
            "local",
        )
        evidence = self.continual.capture(
            goal,
            task_kind="agentic.task",
            source="execution",
            route="agentic",
            intent="agentic",
            context={
                "device": device,
                "app": "",
                "required_tools": required_tools,
                "brain_mode": str(getattr(self.brain, "mode", "") or ""),
            },
            steps=steps,
            verification=verification,
            errors=errors,
            recoveries=recoveries,
            latency_ms=elapsed_ms,
            retries=len(recoveries),
            correlation_id=str(payload.get("task_id", "") or ""),
        )
        result = self.continual.record(evidence)
        self._last_learning = {
            "experience_id": evidence.experience_id,
            "goal": goal[:300],
            "task_kind": evidence.task_kind,
        }
        return result

    def _capture_verified_game_launch_learning(
        self,
        *,
        command: str,
        payload: Mapping[str, Any],
        elapsed_ms: float,
    ) -> dict[str, Any]:
        """Record a game launch ONLY after the launcher verified process + window.

        A launch request, a returned process, or a window probe that never found
        the game is not evidence of a completed launch. The game service's own
        ``launch_verified`` stage is the gate, and its verification text becomes
        the evidence reason; no step is invented for a plan that never ran.
        """
        if not (self.continual.enabled and self.config.continual.capture_requests):
            return {"recorded": False, "reason": "continual capture is disabled"}
        stages = payload.get("stages")
        if not isinstance(stages, Mapping) or stages.get("launch_verified") is not True:
            return {"recorded": False, "reason": "the launch was not verified"}
        game = payload.get("game")
        game_map = game if isinstance(game, Mapping) else {}
        launch = game_map.get("launch")
        launch_map = launch if isinstance(launch, Mapping) else {}
        target = str(
            payload.get("target", "")
            or launch_map.get("name", "")
            or command
        )
        launch_id = str(launch_map.get("launch_id", "") or "")
        verification_text = str(
            launch_map.get("verification", "")
            or "the launcher verified a new process and its window"
        )
        raw_attempt = game_map.get("attempt", 1)
        try:
            attempt = max(1, int(raw_attempt))
        except (TypeError, ValueError):
            attempt = 1
        evidence = self.continual.capture(
            command,
            task_kind="game.launch",
            source="execution",
            route="game_launch",
            intent="game_launch",
            context={
                "device": "desktop",
                "app": "game_launcher",
                "game": target,
                "launch_id": launch_id,
                "brain_mode": str(getattr(self.brain, "mode", "") or ""),
            },
            steps=[
                StepEvidence(
                    step_id=f"game-launch:{launch_id or target}",
                    kind="game_launch",
                    target=target,
                    tool="game_launcher",
                    status="completed",
                    verified=True,
                    attempts=attempt,
                )
            ],
            verification={
                "passed": True,
                "status": "passed",
                "source": "game_launcher",
                "reason": verification_text,
            },
            latency_ms=elapsed_ms,
            retries=max(0, attempt - 1),
            correlation_id=launch_id,
        )
        result = self.continual.record(evidence)
        self._last_learning = {
            "experience_id": evidence.experience_id,
            "goal": str(command)[:300],
            "task_kind": evidence.task_kind,
        }
        return result

    def _continual_plan_suggestion(
        self, command: str, task_kind: str, device: str
    ) -> dict[str, Any]:
        """The advisory suggestion a device plan carries, or {}.

        A plan is the planner's decision, so a suggestion rides BESIDE it under
        ``continual`` with its evidence ids and ``adapt_targets``. It never
        rewrites the planned workflow: the existing planner still owns the plan
        and the existing executor still runs it.
        """
        if not (self.continual.enabled and self.config.continual.capture_requests):
            return {}
        try:
            recommendation = self.continual.recommend(
                command, task_kind=task_kind, context={"device": device, "app": ""}
            ).to_dict()
        except Exception:
            return {}
        return recommendation if recommendation.get("source") != "none" else {}

    def _detect_learning_correction(self, text: str) -> None:
        """A short "no, I meant …" is feedback about the PREVIOUS execution."""
        last = getattr(self, "_last_learning", None) or {}
        experience_id = str(last.get("experience_id", "") or "")
        if not experience_id:
            return
        lower = str(text or "").strip().lower()
        if not lower or len(lower) > 200:
            return
        if not any(lower.startswith(marker) for marker in self._CONTINUAL_CORRECTION_MARKERS):
            return
        try:
            self.continual.feedback(experience_id, "negative", note=str(text)[:200])
        except (KeyError, ValueError):
            return
        finally:
            self._last_learning = {}

    # -- Phase 27: the HTTP surface's application side --------------------

    def continual_status(self) -> dict[str, Any]:
        return {
            **dict(self.continual.status()),
            "restored": dict(getattr(self, "_continual_restore_report", {})),
        }

    def continual_overview(self) -> dict[str, Any]:
        return dict(self.continual.overview())

    def continual_experiences(
        self,
        *,
        task_kind: str = "",
        outcome: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        return dict(
            self.continual.experiences(
                task_kind=task_kind, outcome=outcome, limit=limit, offset=offset
            )
        )

    def continual_experience(self, experience_id: str) -> dict[str, Any]:
        return dict(self.continual.experience(experience_id))

    def continual_delete_experience(self, experience_id: str) -> dict[str, Any]:
        return dict(self.continual.delete(experience_id))

    def continual_feedback(self, body: Mapping[str, Any]) -> dict[str, Any]:
        experience_id = str(body.get("experience_id", "") or "").strip()
        verdict = str(body.get("verdict", "") or "").strip()
        if not experience_id:
            raise ValueError("feedback needs an 'experience_id'")
        if not verdict:
            raise ValueError("feedback needs a 'verdict' (positive or negative)")
        return dict(
            self.continual.feedback(
                experience_id, verdict, note=str(body.get("note", "") or "")
            )
        )

    def continual_signals(
        self, *, task_kind: str = "", direction: str = ""
    ) -> dict[str, Any]:
        return dict(self.continual.signals(task_kind=task_kind, direction=direction))

    def continual_strategies(self) -> dict[str, Any]:
        return dict(self.continual.strategies())

    def continual_proposals(self, *, status: str = "") -> dict[str, Any]:
        return dict(self.continual.proposals(status=status))

    def continual_propose(self, body: Mapping[str, Any]) -> dict[str, Any]:
        proposal = self.continual.propose(str(body.get("task_kind", "") or ""))
        if proposal is None:
            return {
                "proposed": False,
                "reason": (
                    "no proposal: this needs at least "
                    f"{self.config.continual.min_support} distinct verified successes "
                    "of the same step shape for a task kind"
                ),
            }
        return {"proposed": True, "proposal": proposal}

    def continual_validate(self, proposal_id: str) -> dict[str, Any]:
        return dict(self.continual.validate(proposal_id))

    def continual_promote(self, proposal_id: str, *, reason: str = "") -> dict[str, Any]:
        return dict(self.continual.promote(proposal_id, reason=reason))

    def continual_rollback(self, strategy_id: str, *, reason: str = "") -> dict[str, Any]:
        wanted = str(strategy_id or "").strip()
        record = next(
            (
                row
                for row in self.continual.strategies()["strategies"]
                if row["strategy_id"] == wanted
            ),
            None,
        )
        if record is None:
            raise KeyError(f"no strategy {wanted!r}")
        result = self.continual.rollback(str(record["task_kind"]), reason=reason)
        if result is None:
            raise ValueError("this strategy has no previous version to restore")
        return dict(result)

    def continual_recommend(self, body: Mapping[str, Any]) -> dict[str, Any]:
        goal = str(body.get("goal", "") or "").strip()
        if not goal:
            raise ValueError("a recommendation needs a 'goal'")
        context = body.get("context")
        return self.continual.recommend(
            goal,
            task_kind=str(body.get("task_kind", "") or ""),
            context=context if isinstance(context, Mapping) else {},
        ).to_dict()

    def continual_benchmark(self, body: Mapping[str, Any]) -> dict[str, Any]:
        """Run the repeatable benchmark on an ISOLATED engine.

        The benchmark writes its own experience, so it must never pollute the
        live corpus: a measured run would otherwise become evidence for the very
        strategies it is measuring.
        """
        requested = body.get("tasks", self.config.continual.benchmark_tasks)
        try:
            tasks = int(requested)
        except (TypeError, ValueError):
            tasks = self.config.continual.benchmark_tasks
        tasks = max(2, min(12, tasks))
        engine = ContinualLearningEngine(
            store=InMemoryContinualLearningStore(),
            auto_save_seconds=0.0,
            min_support=self.config.continual.min_support,
            min_confidence=self.config.continual.min_confidence,
        )
        return LearningBenchmark(engine, task_count=tasks).run()

    # -- Phase 23: interactive learning's application surface ----------------

    # Every method here is a THIN door onto the manager: it validates what a
    # caller can get wrong (a blank question, an unknown environment, a strategy
    # this build does not have, a rule that does not exist) and returns records
    # the manager produced. No method here runs an action of its own, and none of
    # them invents a summary: the words a user reads are built from the cycle's own
    # recorded steps.

    def learning_status(self) -> dict[str, Any]:
        """What interactive learning can do here, and what it refuses to claim.

        ``restored`` is the boot report — how many objectives came back, what was
        skipped as unreadable, and how many experiments were interrupted — because
        "this restarted and could not verify an experiment" is something a caller has
        to be able to see rather than infer from silence.
        """
        return {
            **dict(self.learning.status()),
            "restored": dict(getattr(self, "_learning_restore_report", {})),
        }

    def learning_environments(self) -> dict[str, Any]:
        """Every environment this build can experiment in, and what it exposes."""
        return dict(self.learning.environments.status())

    def learning_register_environment(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        """Register a deterministic simulator declared as DATA. Simulators only."""
        if not isinstance(spec, Mapping) or not spec:
            raise ValueError(
                "an environment specification needs at least 'rules' (an action name "
                "mapped to the state patch it applies)"
            )
        environment = environment_from_spec(spec, self.learning.environments)
        if environment is None:
            raise ValueError(
                "the specification declares no readable action, so no environment was "
                "created; 'rules' maps an action name to the state patch it applies"
            )
        return dict(environment.status())

    def learning_create_objective(self, body: Mapping[str, Any]) -> dict[str, Any]:
        """A bounded question, with its scope and its ceilings."""
        question = str(body.get("question", "") or "").strip()
        if not question:
            raise ValueError("a learning objective needs a 'question'")
        strategy = str(body.get("strategy", "") or "").strip()
        if strategy and strategy_by_name(strategy, seed=0) is None:
            raise ValueError(
                f"unknown selection strategy {strategy!r}; this build has: "
                f"{', '.join(learning_strategies())}"
            )
        budget = body.get("budget")
        objective = self.learning.create_objective(
            question,
            environment_id=str(body.get("environment_id", "") or ""),
            scope=str(body.get("scope", "") or ""),
            budget=budget if isinstance(budget, Mapping) else None,
            correlation_id=str(body.get("correlation_id", "") or ""),
        )
        return dict(objective.to_dict())

    def learning_objectives(self) -> dict[str, Any]:
        return {
            "objectives": [item.to_dict() for item in self.learning.objectives()],
            "open": [item.objective_id for item in self.learning.open_objectives()],
        }

    def learning_objective(self, objective_id: str) -> dict[str, Any]:
        """One objective with its hypotheses, experiments, runs, steps and evidence."""
        try:
            return dict(self.learning.objective_view(objective_id))
        except ValueError as exc:
            raise KeyError(str(exc)) from exc

    def learning_preview(self, objective_id: str, *, strategy: str = "") -> dict[str, Any]:
        """The candidate experiments, ranked. Nothing is executed."""
        if strategy and strategy_by_name(strategy, seed=0) is None:
            raise ValueError(f"unknown selection strategy {strategy!r}")
        try:
            return dict(self.learning.preview(objective_id, strategy=strategy))
        except ValueError as exc:
            raise KeyError(str(exc)) from exc

    def learning_compare_strategies(self, objective_id: str) -> dict[str, Any]:
        """What each shipped strategy would choose for the same candidates."""
        try:
            return dict(self.learning.compare_strategies(objective_id))
        except ValueError as exc:
            raise KeyError(str(exc)) from exc

    async def learning_run(self, objective_id: str, body: Mapping[str, Any]) -> dict[str, Any]:
        """Run the bounded cycle and report what it did. Nothing is fabricated."""
        strategy = str(body.get("strategy", "") or "").strip()
        if strategy and strategy_by_name(strategy, seed=0) is None:
            raise ValueError(f"unknown selection strategy {strategy!r}")
        raw_max = body.get("max_experiments")
        max_experiments = int(raw_max) if isinstance(raw_max, (int, float)) else None
        try:
            report = await self.learning.run_cycle(
                objective_id,
                approval=bool(body.get("approval", False)),
                max_experiments=max_experiments,
                strategy=strategy,
            )
        except ValueError as exc:
            raise KeyError(str(exc)) from exc
        view = self.learning.objective_view(objective_id)
        return {
            "cycle": report.to_dict(),
            "summary": _learning_summary_text(report.to_dict()),
            "objective": view["objective"],
            "runs": view["runs"],
            "hypotheses": view["hypotheses"],
            # Refused and blocked experiments are part of what happened, so they
            # travel with the report rather than only in the preview.
            "experiments": view["experiments"],
            "rules": view["rules"],
            "evidence": view["evidence"],
            "steps": view["steps"],
        }

    def learning_approve(self, objective_id: str, *, reason: str = "") -> dict[str, Any]:
        """Approve a REAL action for one experiment. Single use."""
        try:
            return dict(self.learning.approve(objective_id, reason=reason))
        except ValueError as exc:
            raise KeyError(str(exc)) from exc

    def learning_reject(self, objective_id: str, *, reason: str = "") -> dict[str, Any]:
        """Refuse an objective; the refusal is recorded as the reason it stopped."""
        try:
            return dict(self.learning.reject(objective_id, reason=reason).to_dict())
        except ValueError as exc:
            raise KeyError(str(exc)) from exc

    def learning_cancel(self, objective_id: str, *, reason: str = "") -> dict[str, Any]:
        """Ask a running cycle to stop at its next checkpoint."""
        try:
            return dict(self.learning.cancel(objective_id, reason=reason).to_dict())
        except ValueError as exc:
            raise KeyError(str(exc)) from exc

    def learning_resume_capability(self, objective_id: str) -> dict[str, Any]:
        """Whether an interrupted objective may be resumed, and why not when it may not."""
        try:
            allowed, reason = self.learning.can_resume(objective_id)
        except ValueError as exc:
            raise KeyError(str(exc)) from exc
        return {"objective_id": objective_id, "resumable": allowed, "reason": reason}

    async def learning_resume(self, objective_id: str, body: Mapping[str, Any]) -> dict[str, Any]:
        """Re-run an interrupted objective when, and only when, that is verifiable."""
        try:
            report = await self.learning.resume(
                objective_id,
                approval=bool(body.get("approval", False)),
                strategy=str(body.get("strategy", "") or ""),
            )
        except ValueError as exc:
            raise KeyError(str(exc)) from exc
        view = self.learning.objective_view(objective_id)
        return {
            "cycle": report.to_dict(),
            "summary": _learning_summary_text(report.to_dict()),
            "objective": view["objective"],
            "runs": view["runs"],
            "hypotheses": view["hypotheses"],
            "experiments": view["experiments"],
            "rules": view["rules"],
        }

    def learning_metrics(self) -> dict[str, Any]:
        """What actually happened, including the inconclusive and refused results."""
        return dict(self.learning.metrics().to_dict())

    def learning_evidence(self, evidence_id: str) -> dict[str, Any]:
        """One evidence reference with its role, kind and the experiment behind it."""
        reference = self.learning.evidence(evidence_id)
        if reference is None:
            raise KeyError(f"no evidence reference {evidence_id!r} in this session")
        hypothesis = self.learning.hypotheses.get(reference.hypothesis_id)
        experiment = self.learning.ledger.get(reference.experiment_id)
        return {
            "evidence": reference.to_dict(),
            "hypothesis": hypothesis.to_dict() if hypothesis is not None else None,
            "experiment": experiment.to_dict() if experiment is not None else None,
            "limitations": [
                "an observation is what the environment reported; a prediction is what was "
                "expected before it ran, and the two are never counted as one thing",
            ],
        }

    def learning_transfer(self, body: Mapping[str, Any]) -> dict[str, Any]:
        """Check one learned rule against cases the caller held out."""
        rule_id = str(body.get("rule_id", "") or "").strip()
        if not rule_id:
            raise ValueError("a transfer check needs a 'rule_id'")
        cases = body.get("held_out")
        if not isinstance(cases, Sequence) or isinstance(cases, (str, bytes)) or not cases:
            raise ValueError(
                "a transfer check needs 'held_out': a list of {action, expected} cases whose "
                "outcomes were observed outside this learning session"
            )
        before = body.get("experiments_before")
        after = body.get("experiments_after")
        try:
            return dict(
                self.learning.transfer_check(
                    rule_id=rule_id,
                    held_out=[item for item in cases if isinstance(item, Mapping)],
                    experiments_before=int(before) if isinstance(before, (int, float)) else 0,
                    experiments_after=int(after) if isinstance(after, (int, float)) else 0,
                )
            )
        except ValueError as exc:
            raise KeyError(str(exc)) from exc

    def _world_event(self, event_type: str, payload: Mapping[str, Any]) -> None:
        """Relay one world-model event onto the application's ONE event bus.

        The engine announces through an injected seam, and this is that seam: the
        type is translated into the build's vocabulary and published with
        ``_announce_soon``, so a payload that does not match its type's declared
        fields is caught where the mistake is. An unknown type is dropped rather
        than guessed at — silence is honest, inventing an event type is not.
        """
        try:
            type_ = EventType(event_type)
        except ValueError:  # a vocabulary this build does not have
            return
        fields = dict(payload)
        correlation = str(fields.pop("correlation_id", "") or "")
        self._announce_soon(type_, correlation_id=correlation, **fields)

    async def _perception_screen_capture(self) -> str:
        """The approval-gated screenshot, adapted to what a frame source wants.

        ``VisionController.capture_screen()`` is the ONE way this build takes a
        screenshot and it already stands behind the approval gate, so a screen
        frame is obtained exactly the way the Vision panel's Describe Screen
        obtains one. This method only turns that envelope into the path a frame
        source reads; a refusal yields an empty string, and the source reports
        the missing image rather than a traceback.
        """
        captured = await self.vision.capture_screen()
        return str(captured.get("screenshot", "") or "")

    async def _novaforge_no_capture(self, _path: str) -> dict[str, Any]:
        """Capture seam for a runner that has none: an honest, non-fresh result."""
        return {
            "fresh": False,
            "verification": "The configured desktop runner has no capture capability.",
        }

    async def _novaforge_no_geometry(self, _title: str) -> None:
        """Geometry seam for a runner that has none: the window is unresolvable."""
        return None

    async def _novaforge_no_windows(self) -> None:
        """Window-list seam for a runner that has none: the probe is unavailable."""
        return None

    def _build_game_service(self, runner: Any) -> GameLaunchService | None:
        """NovaForge's game catalog and launch lifecycle, over the JARVIS seams.

        Every fact comes from the desktop runner the rest of the application
        uses — Steam manifests, the Start Menu index, process identity, memory,
        launch, graceful close — so discovery can never disagree with
        ``launch <game>`` about what is installed. A runner missing any seam
        leaves the service unbuilt; the API then reports game launch as
        unavailable instead of offering half an integration.

        Bounds are configurable because they are machine facts: free memory, a
        startup wait and a shutdown wait differ between a 16 GB laptop and a
        workstation.
        """
        seams = {
            "steam": getattr(runner, "installed_steam_games", None),
            "shortcuts": getattr(runner, "installed_app_targets", None),
            "processes": getattr(runner, "game_processes", None),
            "processes_under": getattr(runner, "game_processes_under", None),
            "launch": getattr(runner, "launch_game_target", None),
            "close": getattr(runner, "close_game_window", None),
            "memory": getattr(runner, "memory_snapshot", None),
        }
        required = {name: seam for name, seam in seams.items() if name != "processes_under"}
        if not all(callable(seam) for seam in required.values()):
            return None
        # ``processes_under`` is an ENHANCEMENT, not a requirement: without it a
        # title whose executable name shares nothing with the game (SFA.exe) is
        # simply harder to verify, and the catalog says so rather than refusing
        # to build the whole integration.
        if not callable(seams["processes_under"]):
            seams["processes_under"] = None
        roots = [
            part.strip()
            for part in os.environ.get("NOVACONTROL_GAME_DIRS", "").split(os.pathsep)
            if part.strip()
        ]
        # The callable() check above is the runtime gate; these casts only tell
        # the type checker what it has already established.
        steam_games = cast(Callable[[], Sequence[Mapping[str, Any]]], seams["steam"])
        shortcuts = cast(Callable[[], Mapping[str, str]], seams["shortcuts"])
        processes = cast(
            Callable[[Sequence[str]], Awaitable[Sequence[Mapping[str, Any]]]],
            seams["processes"],
        )
        launch = cast(Callable[..., Awaitable[Mapping[str, Any]]], seams["launch"])
        close_window = cast(Callable[[str], Awaitable[Mapping[str, Any]]], seams["close"])
        memory = cast(Callable[[], Awaitable[Mapping[str, Any]]], seams["memory"])
        under = cast(
            Callable[[Sequence[str]], Awaitable[Sequence[Mapping[str, Any]]]] | None,
            seams["processes_under"],
        )
        catalog = GameCatalog(
            steam_games=steam_games,
            shortcuts=shortcuts,
            processes=processes,
            processes_under=under,
            configured_dirs=tuple(roots),
        )

        def number(name: str, default: float) -> float:
            try:
                return float(os.environ.get(name, default))
            except (TypeError, ValueError):
                return default

        return GameLaunchService(
            catalog,
            launch=launch,
            processes=processes,
            processes_under=under,
            close_window=close_window,
            memory=memory,
            min_free_gb=number("NOVACONTROL_GAME_MIN_FREE_GB", 2.0),
            max_used_percent=number("NOVACONTROL_GAME_MAX_MEM_PERCENT", 92.0),
            startup_timeout=number("NOVACONTROL_GAME_STARTUP_TIMEOUT", 90.0),
            shutdown_timeout=number("NOVACONTROL_GAME_SHUTDOWN_TIMEOUT", 30.0),
        )

    def _novaforge_experiment_permission(self) -> dict[str, Any]:
        """Revalidate an experiment against the SAME permission layer tools use.

        ``action="observe"`` is passed explicitly because a declaration is what
        decides the level: an id read as a verb is how an innocent name once
        became CRITICAL. ``approved=True`` is the operator approval this lab
        recorded against the exact configuration, so ``check`` is being asked
        the one question left: may this run at all?
        """
        try:
            decision = self.risk.check(
                "novaforge_experiment", action="observe", approved=True
            )
        except Exception as exc:  # noqa: BLE001 - a broken gate refuses, never crashes
            return {
                "checked": True,
                "allowed": False,
                "reason": f"The permission check raised {type(exc).__name__}: {exc}",
            }
        return {
            "checked": True,
            "allowed": bool(getattr(decision, "allow", False)),
            "risk": str(getattr(getattr(decision, "risk", ""), "value", "")),
            "source": str(getattr(decision, "source", "")),
            "reason": str(getattr(decision, "reason", "")),
        }

    def _novaforge_autonomy_resources(self) -> dict[str, Any]:
        """NF-22's admission gate: the machine's room, from the shared governor.

        A CRITICAL machine refuses the run — the phase requires the existing
        resource gate to be respected, and an autonomous session that drives a
        game is exactly the work that must not start on a machine with no room.
        TIGHT is admitted: the run's own budgets, not a memory figure, are what
        bound it, and the reading travels in the run's own record so the panel
        can show what it saw. An unreadable figure stays ``None`` — an absent
        sensor is not permission, and it is not pressure either.
        """
        assessment = self.governor.assess()
        level = assessment.level
        available_ram = assessment.available_ram_bytes
        return {
            "available": True,
            "allow": level is not ResourceLevel.CRITICAL,
            "state": level.value,
            "level": level.value,
            "reason": "; ".join(assessment.reasons)
            or f"The machine reads {level.value}.",
            "available_ram_bytes": available_ram,
        }

    async def _novaforge_publish(self, event_type: str, payload: dict[str, Any]) -> None:
        """Publish a NovaForge event on the application's ONE bus.

        The dashboard's SSE channel relays every event on this bus, so a gaming
        session's state changes are observable without a NovaForge-specific
        stream. The payload names its session and never carries the frame
        bytes — a frame is fetched from its own route, not pushed through an
        event that every connected client would receive.
        """
        await self.event_bus.emit(event_type, source="novaforge", **payload)

    # ── NF-08: the closed loop, wired to the gates that already exist ──────

    def _build_novaforge_observations(
        self, *, describe_timeout: float | None = None, describe: bool = True
    ) -> ObservationBuilder:
        """The observation seams of the CURRENT manager, read at call time.

        ``describe`` is FALSE for the bounded closed loop: a model call is not
        free. A configured VLM on a CPU host can take tens of seconds for one
        frame, which would spend the loop's entire observation budget before it
        can act — measured here at 24 s for a ONE-action loop with a 12 s
        description cap, past a 20 s deadline. The loop therefore observes what
        is MEASURED (frame, window title, OCR) and stays a deterministic control
        loop; the read-only interpret endpoint is the deliberate way to ask a
        model what it sees. A policy that wants model descriptions receives
        them by being handed a builder with ``describe=True``.

        ``describe_timeout`` is the CALLER's budget for a model description, and
        only matters when ``describe`` is on. The interpret endpoint passes the
        model's own deadline, because one deliberate description is exactly
        what it was asked for.
        """
        manager = self.novaforge
        reader = manager.read_frame_text if manager.ocr_reader is not None else None
        describer = self._build_novaforge_vision() if describe else None
        return ObservationBuilder(
            probe=manager.window_probe,
            # Pinned by the session's own HANDLE, never by the title alone: a
            # window whose title merely contains the game's name (a browser tab
            # playing the game, measured) would otherwise supply the pixels that
            # a decision is made from.
            capture=(
                manager.capture_frame_for_observation if manager.capture_supported else None
            ),
            ocr=ScreenTextReader(read_text=reader) if reader is not None else None,
            # When wired, the describer reports its own availability, so an
            # absent model is a REPORTED reason rather than a missing seam and
            # OCR/title evidence keeps working either way.
            describe=describer,
            describe_timeout=(
                (min(12.0, describer.timeout) if describe_timeout is None else describe_timeout)
                if describer is not None
                else 0.05
            ),
        )

    def _build_novaforge_vision(self) -> VisionDescriber:
        """The process's visual interpreter, resolving the live provider per call."""
        if self._novaforge_describer is None:
            self._novaforge_describer = VisionDescriber(
                provider=lambda: self.vision_manager.provider,
                timeout=vision_timeout_from_environment(),
            )
        return self._novaforge_describer

    def _novaforge_vision_reason(self) -> str:
        """Why visual interpretation is unavailable, in THIS build's terms."""
        settings = self.config.vision
        if settings.provider == "none":
            return (
                "Visual interpretation is disabled by configuration "
                "(vision.provider: none); OCR and window-title evidence remain available."
            )
        provider = self.vision_manager.provider
        name = str(getattr(provider, "name", "") or "none")
        model = str(getattr(provider, "model", "") or "")
        described = name + (f"/{model}" if model else "")
        return (
            f"The vision pipeline's provider ({described}) is not image-capable or not "
            "installed; the capability gate refuses it, so no screenshot was sent. OCR "
            "and window-title evidence remain available."
        )

    def _novaforge_vision_capability(self) -> dict[str, Any]:
        """Truthful visual-interpretation capability for the API and the panel."""
        try:
            capability = dict(self._build_novaforge_vision().capability())
        except Exception as exc:  # noqa: BLE001 - a capability report cannot fail a read
            return {
                "available": False,
                "reason": (
                    "The visual interpreter could not report its capability: "
                    f"{type(exc).__name__}: {exc}"
                ),
            }
        if not capability.get("available"):
            capability["reason"] = self._novaforge_vision_reason()
        return capability

    #: The decision policies this build can install. ``ready`` is the NF-08
    #: harness rule and stays the default so an existing caller is unchanged;
    #: ``stages`` is the NF-10 state-dependent policy; ``fixed`` is its honest
    #: baseline. A name that is not here is refused, never silently swapped for
    #: a different policy.
    _NOVAFORGE_POLICIES = {
        "ready": HarnessReadyPolicy,
        "stages": HarnessStagesPolicy,
        "fixed": FixedKeyPolicy,
        # The only policy whose action is NOT a rule this build's author wrote:
        # it shows a vision model the target's own frame and the operator's
        # objective, and sends the ONE bounded action the model chooses. The
        # session's objective and the live viewer are attached per run, so this
        # factory is a placeholder until ``_build_model_policy`` configures it.
        "model": ModelDecisionPolicy,
    }

    @classmethod
    def novaforge_policy_names(cls) -> tuple[str, ...]:
        return tuple(cls._NOVAFORGE_POLICIES)

    def _build_novaforge_loop(
        self,
        *,
        policy: str = "ready",
        limits: LoopLimits | None = None,
        cancel: asyncio.Event | None = None,
        session_id: str = "",
        objective: str = "",
    ) -> ClosedLoopRunner:
        """One runner per run: its observation history must not outlive a run.

        The policy is created here too, so its "nothing left to do" reason
        belongs to this run rather than to whichever run happened last. The
        policy NAME is explicit: a typo must not fall back to another policy
        and quietly report a different experiment than the one requested.
        """
        name = str(policy or "ready")
        factory = self._NOVAFORGE_POLICIES.get(name)
        if factory is None:
            raise ValueError(
                f"Unknown decision policy {policy!r}; installed policies are "
                + ", ".join(sorted(self._NOVAFORGE_POLICIES))
                + "."
            )
        policy_object = (
            self._build_model_policy(session_id=session_id, objective=objective)
            if name == "model"
            else factory()
        )
        return ClosedLoopRunner(
            gateway=self.novaforge,
            # No model call inside the bounded OBSERVATION: see the describe= note
            # on _build_novaforge_observations. A model-backed POLICY makes its
            # own call, with the loop's own decision bound, from the frame the
            # observation carries.
            observations=self._build_novaforge_observations(describe=False),
            policy=policy_object,
            limits=limits,
            cancel=cancel,
        )

    def _build_model_policy(self, *, session_id: str = "", objective: str = "") -> ModelDecisionPolicy:
        """The model-backed policy, bound to THIS run's objective and live viewer.

        The objective is the operator's own words — the loop's request first, then
        the session's mission — because that text is what the model is asked to
        make progress on. The viewer is the process's live vision provider, so
        installing a different VLM changes what NovaForge decides without
        changing this policy.
        """
        record = self.novaforge.get(session_id) if session_id else None
        mission = getattr(record, "mission", None)
        text = str(objective or getattr(mission, "objective", "") or "").strip()
        criteria = str(getattr(mission, "success_criteria", "") or "").strip()
        provider = self.vision_manager.provider
        label = " ".join(
            part
            for part in (
                str(getattr(provider, "name", "") or ""),
                str(getattr(provider, "model", "") or ""),
            )
            if part
        )
        return ModelDecisionPolicy(
            objective=text,
            success_criteria=criteria,
            decide=self._novaforge_decision_seer(),
            viewer_label=label or "the configured vision provider",
            unavailable_reason=(
                ""
                if text
                else "This run has no objective text, so there is nothing for the model to "
                "decide toward. Give the session or the run an objective."
            ),
        )

    def _novaforge_decision_seer(self) -> DecisionSeer:
        """``(prompt, image_path) -> the model's answer``, from the LIVE provider.

        Bounded by the same deadline the rest of the vision path uses, so a model
        that stops answering cannot hold the loop (the loop also has its own
        decision bound). A provider failure RAISES: ``ModelDecisionPolicy`` turns
        that into a reported refusal, which is different from an empty answer.
        """

        async def see(prompt: str, image_path: str) -> str:
            provider = self.vision_manager.provider
            if provider is None:
                raise RuntimeError("no vision provider is configured")
            if not bool(getattr(provider, "available", False)):
                raise RuntimeError(
                    f"the vision provider ({getattr(provider, 'name', 'none')}) cannot see images"
                )
            # STRUCTURED, because this is a decision and not a description: the
            # loop needs one parseable action. On a local reasoning VLM the
            # prose path spends its whole budget thinking and returns nothing
            # (measured: 163 s, empty answer), while the structured path skips
            # the reasoning and answers in 78 s.
            return await asyncio.wait_for(
                provider.see(prompt=prompt, image_path=image_path, structured=True),
                timeout=vision_timeout_from_environment(),
            )

        return see

    def _novaforge_policy_capability(self, name: str) -> dict[str, Any]:
        """One installed policy's truthful capability row.

        A policy that cannot describe itself is reported as unavailable with the
        error, never omitted: a caller choosing from the list must see the row
        that cannot be used.
        """
        factory = self._NOVAFORGE_POLICIES[name]
        try:
            policy = (
                self._build_model_policy() if name == "model" else factory()
            )
            data = (
                dict(policy.capability())
                if hasattr(policy, "capability")
                else {
                    "policy": getattr(policy, "name", name),
                    "available": bool(getattr(policy, "available", False)),
                    "model_backed": False,
                    "reason": "The policy did not report a capability.",
                }
            )
        except Exception as exc:  # noqa: BLE001 - a capability read cannot fail the route
            data = {
                "policy": name,
                "available": False,
                "model_backed": False,
                "reason": f"The policy could not report its capability: {type(exc).__name__}: {exc}",
            }
        data["id"] = name
        data.setdefault("version", 0)
        return data

    def _novaforge_loop_capability(self) -> dict[str, Any]:
        """What the decision pipeline can do on THIS host, for /capabilities.

        A loop nobody installed must not be reported as present, and a policy
        that is deterministic must not be dressed up as a gameplay brain.
        """
        try:
            capability = dict(self._build_novaforge_loop().capability()["closed_loop"])
        except Exception as exc:  # noqa: BLE001 - a capability report cannot fail a boot
            return {
                "available": False,
                "reason": (
                    "The closed loop could not report its capability: "
                    f"{type(exc).__name__}: {exc}"
                ),
            }
        capability["vision"] = self._novaforge_vision_capability()
        # NF-10: every installed policy, named, so a caller can choose one and
        # see whether it is model-backed WITHOUT reading the source.
        capability["policies"] = [
            self._novaforge_policy_capability(name)
            for name in self._NOVAFORGE_POLICIES
        ]
        if self.novaforge.action_runner is None:
            capability["available"] = False
            capability["reason"] = (
                "No gameplay injector is wired, so a decision could not be executed."
            )
        return capability

    async def run_novaforge_loop(
        self, session_id: str, payload: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Run the closed loop once against a live session, inside its bounds.

        Nothing here injects input or re-implements a gate: every action goes
        through ``plan_action``/``execute_action``, so a stopped session, a lost
        foreground window, a spent budget or a Guardian denial stops the loop
        for the reason the manager would have given a person.
        """
        data = dict(payload or {})
        if self.novaforge.get(session_id) is None:
            raise KeyError(session_id)
        policy_name = str(data.get("policy") or "ready").strip()
        if policy_name not in self._NOVAFORGE_POLICIES:
            raise MissionValidationError(
                [
                    f"Unknown policy {policy_name!r}; choose one of "
                    + ", ".join(sorted(self._NOVAFORGE_POLICIES))
                    + "."
                ]
            )
        defaults = LoopLimits()
        # A model-backed policy needs a decision budget that can cover ONE
        # inference, or the loop stops a decision that was still being made. It
        # defaults to the vision path's own deadline plus a margin, and a caller
        # may state its own (bounded by LoopLimits). A deterministic policy pays
        # nothing for a model call, so it keeps the tight default.
        default_decision_timeout = (
            vision_timeout_from_environment() + 15.0
            if policy_name == "model"
            else defaults.decision_timeout_seconds
        )
        raw_actions = data.get("max_actions")
        raw_deadline = data.get("deadline_seconds")
        try:
            # Blank means "use the default"; an explicit 0 must reach validation
            # and be refused, not be swallowed by a truthiness check.
            max_actions = int(
                defaults.max_actions if raw_actions in (None, "") else raw_actions
            )
            deadline = float(
                defaults.deadline_seconds if raw_deadline in (None, "") else raw_deadline
            )
        except (TypeError, ValueError) as exc:
            raise MissionValidationError(
                ["max_actions must be a whole number and deadline_seconds a number."]
            ) from exc
        raw_decision = data.get("decision_timeout_seconds")
        try:
            decision_timeout = (
                default_decision_timeout
                if raw_decision in (None, "")
                else float(raw_decision)
            )
        except (TypeError, ValueError) as exc:
            raise MissionValidationError(
                ["decision_timeout_seconds must be a number."]
            ) from exc
        limits = LoopLimits(
            max_actions=max_actions,
            deadline_seconds=deadline,
            decision_timeout_seconds=decision_timeout,
        )
        problems = limits.errors()
        if problems:
            raise MissionValidationError(problems)
        if session_id in self._novaforge_loops:
            raise SessionConflictError(
                "A closed loop is already running for this session; cancel it first."
            )
        cancel = asyncio.Event()
        self._novaforge_loops[session_id] = cancel
        try:
            runner = self._build_novaforge_loop(
                policy=policy_name,
                limits=limits,
                cancel=cancel,
                session_id=session_id,
                objective=str(data.get("objective") or ""),
            )
            result = await runner.run(
                session_id,
                verify_before_first_action=bool(data.get("verify_first", True)),
            )
        finally:
            self._novaforge_loops.pop(session_id, None)
        trial = self._record_novaforge_trial(result)
        payload = result.to_dict()
        payload["trial"] = trial
        # Aggregates for every policy run in THIS process, computed by the one
        # evaluation module rather than re-derived in the route or the panel.
        payload["policy_summaries"] = summaries_by_policy(self._novaforge_trials)
        return payload

    #: How many trial rows a process keeps for the panel. A cap is a promise
    #: that trial history cannot grow without bound; the acceptance artifact
    #: remains the full record.
    NOVAFORGE_TRIAL_LIMIT = 50

    def _record_novaforge_trial(self, result: LoopResult) -> dict[str, Any]:
        """Record one finished run as a comparable trial row.

        It runs nothing and decides nothing: the row is read from the loop's own
        result, using the same ``PolicyTrial`` the acceptance script uses, so a
        panel number and a reported number cannot disagree about what happened.
        """
        self._novaforge_trial_count += 1
        trial = PolicyTrial.from_loop(result, trial=self._novaforge_trial_count)
        self._novaforge_trials.append(trial)
        overflow = len(self._novaforge_trials) - self.NOVAFORGE_TRIAL_LIMIT
        if overflow > 0:
            del self._novaforge_trials[:overflow]
        return dict(trial_rows([trial])[0])

    def novaforge_trial_history(self) -> dict[str, Any]:
        """Policy trials recorded by THIS process, with their aggregates.

        Refused, failed and inconclusive runs are kept: a history that only
        shows the successes is a marketing page, not a record. The rows are
        compact (no per-step payloads) because the loop response already
        carries the steps of the run it reports.
        """
        return {
            "trials": trial_rows(self._novaforge_trials),
            "summaries": summaries_by_policy(self._novaforge_trials),
            "limit": self.NOVAFORGE_TRIAL_LIMIT,
            "durable": False,
            "note": (
                "Trial history covers this process only; it is not persisted. "
                "The acceptance script's JSON artifact is the durable record, and "
                "only the objective verifier decides whether a trial succeeded."
            ),
        }

    # ── NovaForge plan approval: the operator's token, not a request flag ─────
    # NF-20 recorded the gap: `/plan/execute` accepted `approved: true`, a flag an
    # authenticated caller can set for itself, so the approval existed only as
    # text in the request. A plan now carries the SAME server-minted, single-use,
    # time-limited token the desktop/browser/phone command plans carry, and the
    # execute route consumes it before anything is dispatched.

    #: The two shapes the NovaForge plan routes serve a plan in: the build and
    #: replan receipts carry it under `plan`, the status view under `current`.
    FORGE_PLAN_KEYS = ("plan", "current")

    def forge_plan_receipt(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Serve one NovaForge plan receipt, minting the approval token it needs.

        Only a plan that is actually awaiting approval gets a token: a plan whose
        policy requires none carries no token and needs none to run, so this can
        never turn a plan that did not require approval into one that does.
        """
        if not isinstance(payload, dict):
            return payload
        for key in self.FORGE_PLAN_KEYS:
            plan = payload.get(key)
            if not isinstance(plan, dict):
                continue
            approval = plan.get("approval")
            if not isinstance(approval, dict) or not approval.get("required"):
                continue
            if str(approval.get("status") or "") != "pending":
                continue
            plan_id = str(plan.get("plan_id") or "").strip()
            if plan_id:
                approval["token"] = self._mint_approval(plan_id, plan)
        return payload

    async def execute_forge_plan(
        self, session_id: str, payload: Mapping[str, Any]
    ) -> dict[str, Any]:
        """Execute ONE NovaForge plan, guarded by the server-issued approval token.

        The token is bound to the plan id, expires with the approval window and is
        consumed exactly once, so `approved: true` alone runs nothing: a missing,
        unknown, expired or replayed token raises ValueError (HTTP 403) and no
        input is dispatched. A plan that is NOT awaiting approval — a policy that
        does not require it, or one that already ran — is passed through untouched,
        because the planner already answers those cases itself.
        """
        plan_id = str(payload.get("plan_id") or "").strip()
        if plan_id and payload.get("approved") is True:
            gate = self.novaforge.plan_gate(plan_id)
            approval = dict(gate.get("approval") or {})
            awaiting = (
                str(gate.get("status") or "") == "awaiting_approval"
                and bool(approval.get("required"))
            )
            if awaiting:
                token = str(payload.get("approval_token") or "").strip()
                if not token:
                    raise ValueError(
                        "Executing a NovaForge plan requires an approval token. Build the "
                        "plan again, review it, then execute with the token from that "
                        "preview — `approved` on its own is not an approval."
                    )
                self._consume_approval(token, plan_id)
        return await self.novaforge.execute_plan(session_id, payload)

    async def interpret_novaforge_frame(self, session_id: str) -> dict[str, Any]:
        """Describe the session target's CURRENT frame with the vision model.

        Read-only: this captures, reads and asks a model, and returns the typed
        interpretation with its evidence references. It cannot plan, approve or
        execute anything, and the verdict for an objective remains the
        verifier's. When no image-capable model is wired the observation is
        still returned (title/OCR evidence) with the capability reason saying
        why no interpretation exists.
        """
        record = self.novaforge.get(session_id)
        if record is None:
            raise KeyError(session_id)
        target = getattr(record, "target", None)
        if target is None:
            raise MissionValidationError(
                [
                    "The session has not validated a target window, so there is no "
                    "frame to interpret."
                ]
            )
        describer = self._build_novaforge_vision()
        observation = await self._build_novaforge_observations(
            describe_timeout=describer.timeout + 1.0
        ).observe(
            int(getattr(target, "handle", 0) or 0),
            pid=int(getattr(target, "pid", 0) or 0) or None,
        )
        vision = observation.vision
        return {
            "session_id": session_id,
            "observation": summarise(observation, limit=300),
            "frame": dict(observation.frame) if observation.frame else None,
            "vision": vision,
            # What was MEASURED, named, so a reader can tell it from the model's
            # description without parsing prose.
            "measured": [str(item.get("method") or "") for item in observation.evidence],
            "conflicts": list(observation.conflicts),
            "capability": self._novaforge_vision_capability(),
        }

    def cancel_novaforge_loop(self, session_id: str) -> dict[str, Any]:
        """Ask a running loop to stop before its next action (idempotent).

        A loop that is not running is a 200 with ``cancelled: false`` and the
        reason: the caller needs to know the loop it thinks is running is not.
        """
        cancel = self._novaforge_loops.get(session_id)
        if cancel is None:
            return {
                "session_id": session_id,
                "cancelled": False,
                "reason": "No closed loop is running for this session.",
            }
        cancel.set()
        return {
            "session_id": session_id,
            "cancelled": True,
            "reason": "The loop will stop before its next action, not mid-action.",
        }

    async def _perception_window_details(self) -> list[dict[str, Any]] | None:
        """Window geometry/ownership/state for the perception engine.

        The title-only probe remains for compatibility; this richer seam is
        what supplies observed element coordinates and minimized/foreground
        state without inventing either.
        """
        probe = getattr(self.desktop.runner, "window_details", None)
        if probe is None:
            return None
        details = await probe()
        return list(details) if details is not None else None

    async def _perception_window_probe(self) -> list[str] | None:
        """Visible windows, for the agentic perception engine's probe seam.

        Reads the OS through the desktop runner, which is the only component
        that enumerates windows. A runner that cannot do it answers None —
        which the engine records as "the probe could not read windows", never
        as "there are no windows", because those two facts lead to opposite
        conclusions about an observation.
        """
        probe = getattr(self.desktop.runner, "window_lines", None)
        if probe is None:
            return None
        lines = await probe()
        return [str(line) for line in lines] if lines is not None else None

    async def _perception_screen_text(self, screenshot_path: str) -> list[dict[str, Any]] | None:
        """Real text read off a screenshot, for agentic observation.

        The same Windows OCR engine the vision-guided click matches labels
        with, so an observation can carry text that was genuinely recognized on
        screen without any vision model installed. None means the OCR engine is
        unavailable — deliberately distinct from "the screen had no text".
        """
        from novacontrol.desktop.vision_guide import screen_text

        return await screen_text(screenshot_path)

    # ── Phase 24: the goal-planning builder and its one seam ─────────────

    def _build_goal_planning(self) -> GoalManager:
        """The goal manager, wired to the collaborators this application owns.

        Every collaborator is one the rest of the build already uses: Phase 22's
        world model for grounding (read-only), the SAME JSON state store for
        persistence (one key per goal), Phase 23's rule book for an outcome
        estimate that can cite a learned rule, the SAME ``self.risk`` permission
        layer the tool executor gates on, the SAME event bus (through
        ``_planning_event``), and the application's own ``workflow_executor`` as
        the ONLY thing that runs a step.

        Every optional provider is wired only when a deployment asked for it AND
        the collaborator exists: with no world model the grounding service reports
        every fact as an assertion, with no learned rule the estimator falls back
        to the task's own declared effect, and neither substitution is dressed up
        as the thing it replaced. A disabled section still builds a manager, so
        the status surface answers honestly instead of raising.
        """
        settings = self.config.goal_planning
        world = self.world if (settings.use_world_model and self.world is not None) else None
        grounding = StateGroundingService(
            world=world,
            stale_after_seconds=settings.stale_after_seconds,
        )
        rules = (
            getattr(self.learning, "book", None)
            if settings.use_learned_rules
            else None
        )
        estimator = OutcomeEstimator(
            world_predictor=self._planning_world_predictor if world is not None else None,
            learned_rules=rules,
        )
        budget = PlanningBudget(
            max_expansions=settings.max_expansions,
            max_candidates=settings.max_candidates,
            max_seconds=settings.search_seconds,
            max_depth=settings.max_depth,
        )
        repository = (
            JsonGoalRepository(self.state_store)
            if self.state_store is not None and settings.persist
            else None
        )
        manager = GoalManager(
            executor=self.workflow_executor,
            grounding=grounding,
            estimator=estimator,
            ranker=PlanRanker(),
            policy=ActionPolicy(permissions=self.risk),
            permissions=self.risk,
            repository=repository,
            observer=self._planning_event,
            budget=budget,
            stale_after_seconds=settings.stale_after_seconds,
        )
        self._goal_defaults: dict[str, Any] = {
            "max_steps": settings.max_steps,
            "max_replans": settings.max_replans,
            "max_seconds": settings.max_seconds,
            "max_candidates": settings.max_candidates,
        }
        self._goal_restore_report: dict[str, Any] = {}
        self._goal_planning_enabled = bool(settings.enabled)
        if repository is not None and settings.enabled:
            # Boot restore, reported and never raised: a corrupt or absent store is
            # the same state a first run has.
            self._goal_restore_report = manager.restore()
        return manager

    # ── Phase 25: the embodied builder and its one seam ──────────────────

    def _build_embodied(self) -> EmbodiedManager:
        """The session manager, wired to the collaborators this application owns.

        Every collaborator is one the rest of the build already uses: Phase 24's
        goal manager selects and authorizes every input, Phase 22's world model
        takes the observations as observed facts (and is what the plan's
        fresh-state gate reads back, which is how "observe → decide → act" closes
        on itself), the SAME ``self.risk`` permission layer decides what an input
        may do, every input is appended to the SAME shared automation audit trail
        the device controllers write to (the manager owns its instance, exactly
        as those controllers do), the SAME event bus carries the announcements,
        and the SAME JSON state store holds the sessions.

        An environment the operator has not allowed is refused by NAME rather
        than by whether an adapter happens to be registered, and being switched
        off still builds a manager so the status surface answers honestly
        instead of raising.
        """
        settings = self.config.embodied
        store = self.state_store if settings.persist else None
        manager = EmbodiedManager(
            world=self.world,
            goals=self.goals,
            permissions=self.risk,
            observer=self._embodied_event,
            store=store,
            settings=settings.to_mapping(),
        )
        self._embodied_enabled = bool(settings.enabled)
        self._embodied_restore_report: dict[str, Any] = {}
        if store is not None and settings.enabled:
            # Boot restore, reported and never raised. A restored session comes
            # back INTERRUPTED with ``needs_revalidation`` set: no input reaches
            # an environment until the session has been revalidated against a
            # fresh reading, and that rule is enforced by the input door rather
            # than remembered by a caller.
            self._embodied_restore_report = manager.restore()
        return manager

    def _embodied_event(self, kind: str, payload: Mapping[str, Any]) -> None:
        """Relay one embodied-session event onto the application's ONE bus."""
        try:
            type_ = EventType(kind)
        except ValueError:  # a vocabulary this build does not have
            return
        fields = dict(payload)
        correlation = str(fields.pop("correlation_id", "") or "") or str(
            fields.get("session_id", "") or ""
        )
        self._announce_soon(type_, correlation_id=correlation, **fields)

    def embodied_status(self) -> dict[str, Any]:
        """What embodied sessions can do here, and what they refuse to claim.

        Counts, statuses, the environment table with its live availability, the
        ceilings in force, the input door's name and scope, the boot restore
        report and the capability table. An operator surface: no observation
        body, no frame and no trajectory.
        """
        status = dict(self.embodied.status())
        status["enabled"] = bool(getattr(self, "_embodied_enabled", True))
        status["restored"] = dict(getattr(self, "_embodied_restore_report", {}))
        status["capabilities"] = list(embodied_capability_rows(self.embodied))
        return status

    def embodied_overview(self) -> dict[str, Any]:
        """The phase's own statement of what it ships and what it refuses."""
        from novacontrol.embodied import overview

        return dict(overview())

    def embodied_environments(self) -> dict[str, Any]:
        """The environments this build may drive, and the scenarios each offers."""
        return {
            "environments": [item.to_dict() for item in self.embodied.environments()],
            "allowed": list(self.embodied.settings.environments),
            "scenarios": list(self.embodied.scenarios()),
        }

    def embodied_sessions(self) -> dict[str, Any]:
        """Every session this process holds, with its lifecycle state.

        Each row carries the LIFECYCLE only — id, environment, status, the
        counters — because a list is an operator surface. The record itself
        (objective outcome, observation, trajectory, evaluation) lives on the
        single-session view; a list that embedded whole records would make the
        lightest surface the heaviest one.
        """
        return {
            "sessions": [
                _embodied_session_row(session) for session in self.embodied.sessions()
            ],
            "summary": self.embodied.summary(),
        }

    def embodied_view(self, session_id: str) -> dict[str, Any]:
        """One session's record: objective, verdict, trajectory and evaluation."""
        try:
            return dict(self.embodied.view(session_id))
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    def embodied_create_session(self, body: Mapping[str, Any]) -> dict[str, Any]:
        """Record a session. Runs NOTHING — creating is not starting.

        The body carries the ``objective`` (its ``request`` and the
        ``success_conditions`` that define done, as ``key=value`` strings), the
        optional ``environment_id``, ``scenario`` and ``faults``, plus whatever
        budget the caller wants (clamped by configuration, never raised above
        it). An unmeasurable objective is refused here rather than run until the
        budget dies.
        """
        if not isinstance(body.get("objective"), Mapping):
            raise ValueError("a session needs an 'objective' mapping")
        scenario = str(body.get("scenario", "") or "").strip() or None
        faults = body.get("faults")
        if faults is not None and not isinstance(faults, Mapping):
            raise ValueError("'faults' must be a mapping of fault names to counts")
        session = self.embodied.create_session(
            environment_id=str(body.get("environment_id", "gridworld") or "gridworld"),
            objective=dict(body["objective"]),
            scenario=scenario,
            faults=dict(faults) if isinstance(faults, Mapping) else None,
        )
        return self.embodied.view(session.session_id)

    async def embodied_run_session(
        self, session_id: str, body: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Drive one session's bounded loop to an ending, and report it."""
        payload = dict(body or {})
        requested = payload.get("max_actions")
        try:
            max_actions = int(requested) if requested is not None else None
        except (TypeError, ValueError) as exc:
            raise ValueError("'max_actions' must be a whole number") from exc
        try:
            state = await self.embodied.run_session(session_id, max_actions=max_actions)
        except KeyError as exc:
            raise KeyError(str(exc)) from exc
        return dict(state.to_dict())

    def embodied_pause_session(
        self, session_id: str, body: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Pause a session: its held inputs are released before the status moves."""
        reason = str(dict(body or {}).get("reason", "") or "")
        try:
            return dict(self.embodied.pause(session_id, reason).to_dict())
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    def embodied_resume_session(self, session_id: str) -> dict[str, Any]:
        """Resume a paused session — as NOT revalidated."""
        try:
            return dict(self.embodied.resume(session_id).to_dict())
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    def embodied_cancel_session(
        self, session_id: str, body: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Cancel a session. Cancelling is not deleting: the record stays readable."""
        reason = str(dict(body or {}).get("reason", "") or "")
        try:
            return dict(self.embodied.cancel(session_id, reason).to_dict())
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    # ── Phase 26: generalization evaluation's application surface ────────────

    # Every method here is a THIN door onto the manager: it validates what a
    # caller can get wrong (an unknown run id, a family this build does not
    # have) and returns records the manager produced. No method here trains
    # anything, writes a dataset, promotes a candidate or produces a score the
    # per-family metrics did not measure.

    def _build_generalization(self) -> GeneralizationManager:
        """The evaluation manager, wired to the collaborators this application owns.

        Every collaborator is one the rest of the build already uses: the SAME
        JSON state store holds the runs (one key, bounded by ``keep_runs``), the
        SAME event bus carries the announcements through the injected seam, and
        the brain is passed only so the provider posture can be reported HONESTLY
        — this build's deterministic path answers without a model, and a wired
        model may only ever propose candidates that the evaluator then verifies.

        Being switched off still builds a manager, so the status surface answers
        honestly instead of raising on a deployment that disabled the benchmark.
        """
        settings = self.config.generalization
        store = self.state_store if settings.persist else None
        manager = GeneralizationManager(
            settings=settings.to_mapping(),
            store=store,
            observer=self._generalization_event,
            provider=getattr(self, "brain", None),
            provider_detail="the local brain may propose candidates; every proposal is "
            "verified by the evaluator before it counts",
        )
        self._generalization_enabled = bool(settings.enabled)
        self._generalization_restore_report: dict[str, Any] = {}
        if store is not None and settings.enabled:
            # Boot restore, reported and never raised: an unreadable run record
            # is skipped with the reason, which is the honest ending for a file
            # this build cannot parse.
            self._generalization_restore_report = manager.restore()
        return manager

    def _generalization_event(self, kind: str, payload: Mapping[str, Any]) -> None:
        """Relay one evaluation event onto the application's ONE bus.

        The manager announces through an injected seam, and this is that seam. An
        unknown kind is dropped rather than guessed at — silence is honest,
        inventing an event type is not.
        """
        try:
            type_ = EventType(kind)
        except ValueError:  # a vocabulary this build does not have
            return
        fields = dict(payload)
        correlation = str(fields.pop("correlation_id", "") or "") or str(
            fields.get("run_id", "") or ""
        )
        self._announce_soon(type_, correlation_id=correlation, **fields)

    def generalization_status(self) -> dict[str, Any]:
        """What this build can measure about its own generalization, and what it will not.

        The corpus and its split counts, the leakage verdict, the six families,
        the solvers and baselines, the operator vocabulary, the ceilings in
        force, the run counters, the provider posture, the boot restore report
        and the capability table with its honest states. No score appears here
        unless a run actually produced one.
        """
        status = dict(self.generalization.status())
        status["enabled"] = bool(getattr(self, "_generalization_enabled", True))
        status["restored"] = dict(getattr(self, "_generalization_restore_report", {}))
        status["capabilities"] = list(generalization_capability_rows(self.generalization))
        return status

    def generalization_overview(self) -> dict[str, Any]:
        """The phase's own statement of what it ships and what it refuses."""
        from novacontrol.generalization import overview

        return dict(overview())

    def generalization_tasks(self, query: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """The registered tasks, filtered by family/split/difficulty.

        Answers WITHOUT the expected outputs: a task list is a surface a person
        browses, and printing the answer key next to every held-out input would
        put the key where the next experiment can see it. The answers live on a
        single task view, which says so explicitly.
        """
        params = dict(query or {})
        split: Any | None = None
        requested_split = str(params.get("split") or "").strip()
        if requested_split and requested_split.lower() != "any":
            try:
                split = Split(requested_split)
            except ValueError as exc:
                raise ValueError(
                    f"split {requested_split!r} is not one this build has: "
                    + ", ".join(item.value for item in Split)
                ) from exc
        difficulty: Any | None = None
        requested_difficulty = str(params.get("difficulty") or "").strip()
        if requested_difficulty and requested_difficulty.lower() != "any":
            try:
                difficulty = Difficulty(requested_difficulty)
            except ValueError as exc:
                raise ValueError(
                    f"difficulty {requested_difficulty!r} is not one this build has: "
                    + ", ".join(item.value for item in Difficulty)
                ) from exc
        tasks = self.generalization.tasks(
            family_id=str(params.get("family") or ""),
            split=split,
            difficulty=difficulty,
        )
        return {
            "tasks": [
                task.to_dict(include_answer=False)
                for task in tasks
            ],
            "count": len(tasks),
            "answers_withheld": True,
            "why": (
                "a task list never carries the expected outputs: the answers live on the "
                "single-task view so a browsing surface cannot leak a held-out key"
            ),
            "families": [item.to_dict() for item in self.generalization.families()],
        }

    def generalization_task(self, task_id: str) -> dict[str, Any]:
        """One task, whole — including its answer key, which is what it is for."""
        try:
            return self.generalization.task(task_id).to_dict(include_answer=True)
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    def generalization_families(self) -> dict[str, Any]:
        """The task families, each with its own success condition and verifier.

        Deliberately a list rather than one blended score: the families are
        measured in different units, so per-family metrics are what a reader
        compares, and an aggregate would hide a family failing behind a mean.
        """
        return {
            "families": [item.to_dict() for item in self.generalization.families()],
            "aggregate_score": None,
            "why": (
                "no single score is reported: grid exact-matches, planning outcomes "
                "and tool choices are not the same unit"
            ),
        }

    def generalization_splits(self) -> dict[str, Any]:
        """How the corpus is split, with the three-way leakage verdict attached."""
        return dict(self.generalization.splits())

    def generalization_operators(self) -> dict[str, Any]:
        """The transformation library as rows — what the search may say out loud."""
        return {
            "operators": [item.to_dict() for item in OPERATORS],
            "supported_rules": list(GRID_RULES_SUPPORTED),
            "max_depth": MAX_DEPTH,
            "note": (
                "an operator is a pure function with no task id and no answer in it; the "
                "search proposes parameters from the examples and believes nothing until "
                "every example is reproduced exactly"
            ),
        }

    def generalization_register_task(self, body: Mapping[str, Any]) -> dict[str, Any]:
        """Register one task on this process's corpus. Runs NOTHING.

        A task is a definition with a success condition and an answer key, not an
        evaluation. Refusals are specific (the reason is the value of a refusal):
        an id already in use, an unverifiable task, a verifier this build does not
        implement. Registration is in-memory; the RUNS are what persists.
        """
        if not isinstance(body, Mapping):
            raise ValueError("a task must be a mapping")
        try:
            task = self.generalization.register_task(body)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        return task.to_dict(include_answer=True)

    def generalization_evaluate(self, body: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Run one bounded evaluation and return the run it produced.

        A baseline and the candidate run over the SAME tasks with the SAME
        budget, the leakage check runs first, and a dirty split REFUSES the run.
        The returned payload is the run itself: the per-family metrics, the
        classified failures, the settings the run was frozen with and the
        fingerprint that makes a repeat reproducible.
        """
        try:
            run = self.generalization.evaluate(body)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        return dict(self.generalization.view(run.run_id))

    def generalization_runs(self) -> dict[str, Any]:
        """The stored runs as TRIMMED rows — summaries, never the result bodies."""
        return {
            "runs": self.generalization.run_rows(),
            "count": len(self.generalization.runs()),
        }

    def generalization_view(self, run_id: str) -> dict[str, Any]:
        """One run, whole: settings, metrics per family, failures and results."""
        try:
            return dict(self.generalization.view(run_id))
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    def generalization_compare(self, baseline_run_id: str, candidate_run_id: str) -> dict[str, Any]:
        """Two stored runs compared task by task; neither run is modified."""
        try:
            return dict(self.generalization.compare(baseline_run_id, candidate_run_id).to_dict())
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    def generalization_failures(self, run_id: str = "") -> dict[str, Any]:
        """Classified failures grouped by category, with the advice that belongs to each."""
        try:
            records = self.generalization.failures(run_id)
            groups = self.generalization.failure_groups(run_id)
        except KeyError as exc:
            raise KeyError(str(exc)) from exc
        return {
            "run_id": run_id,
            "failures": [record.to_dict() for record in records],
            "groups": {key: list(value) for key, value in groups.items()},
            "count": len(records),
        }

    def generalization_recommendations(self, run_id: str = "") -> dict[str, Any]:
        """Structured, NON-EXECUTING improvement recommendations from real failures.

        Nothing here schedules a training run, writes a dataset or changes a
        weight: a recommendation names the recurring category, the tasks that
        produced it and the advice that belongs to it, and running a training
        phase from it is a different, explicitly authorized act.
        """
        try:
            items = self.generalization.recommendations(run_id)
        except KeyError as exc:
            raise KeyError(str(exc)) from exc
        return {
            "run_id": run_id,
            "recommendations": [item.to_dict() for item in items],
            "count": len(items),
            "executes_anything": False,
        }

    def generalization_export(self, run_id: str) -> dict[str, Any]:
        """A report payload for review: the run, the corpus, the library, the cost."""
        try:
            return dict(self.generalization.export(run_id))
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    # -- Phase 26 §13: the game-evaluation contracts, read from real sessions ──

    def generalization_game_eval_contracts(self) -> dict[str, Any]:
        """The nine contracts the post-Phase-26 game evaluation will be measured on.

        Definitions and their sources — nothing more. A contract with no session
        behind it reports no figure, and no gameplay capability is claimed: these
        are the measurements, not a game.
        """
        return {
            "contracts": generalization_game_contracts(),
            "environment": "the Phase 25 embodied session record",
            "gameplay_claimed": False,
            "next_milestone": "the dedicated post-Phase-26 game-playing evaluation",
        }

    def generalization_game_eval(self) -> dict[str, Any]:
        """The contracts measured over the embodied sessions this build actually ran.

        Every row names the environment it summarised, so a simulated session is
        never presented as gameplay, and any figure the records did not measure
        comes back ``None`` rather than as a zero. When there are no sessions yet
        the report says so instead of returning an empty scorecard that reads as
        a perfect one.
        """
        sessions = list(self.embodied.sessions())
        reports = [
            dict(self.embodied.view(session.session_id))
            for session in sessions
        ]
        payload = evaluate_embodied_sessions(reports)
        payload["sessions_measured"] = len(reports)
        payload["gameplay_claimed"] = False
        if not reports:
            payload["note"] = (
                "no embodied session has been run in this installation yet, so there is "
                "nothing to measure — which is an empty report, not a zero score"
            )
        return payload

    def _planning_event(self, kind: str, payload: Mapping[str, Any]) -> None:
        """Relay one planning event onto the application's ONE event bus.

        The manager announces through an injected seam, and this is that seam. An
        unknown kind is dropped rather than guessed at — silence is honest,
        inventing an event type is not.
        """
        try:
            type_ = EventType(kind)
        except ValueError:  # a vocabulary this build does not have
            return
        fields = dict(payload)
        correlation = str(fields.pop("correlation_id", "") or "")
        self._announce_soon(type_, correlation_id=correlation, **fields)

    def _planning_world_predictor(self, action: str) -> Mapping[str, Any] | None:
        """Phase 22's projection for an action, or None when it cannot say.

        This is an ADAPTER, not a predictor: it asks the world model's own
        prediction service and returns the projected state only when that service
        actually answered. ``model_unavailable``/``unsupported``/``failed`` and a
        resource block are all None, which the estimator reports as UNAVAILABLE
        rather than as a plausible-looking default.
        """
        world = getattr(self, "world", None)
        if world is None or not action:
            return None
        try:
            result = world.predict({"action": action, "horizon": 1})
        except Exception:  # noqa: BLE001 - a predictor that raises is unavailable
            return None
        status = getattr(getattr(result, "status", None), "value", "")
        if status != "predicted":
            return None
        predicted = getattr(result, "predicted", None)
        return dict(predicted) if isinstance(predicted, Mapping) and predicted else None

    # -- Phase 24: goal planning's application surface ------------------------

    # Every method here is a THIN door onto the manager: it validates what a
    # caller can get wrong (a blank request, an unknown goal id, a task that is
    # not a mapping) and returns records the manager produced. No method here
    # runs an action of its own, none of them turns a plan into a claim of
    # success, and none of them invents a summary.

    def goal_planning_status(self) -> dict[str, Any]:
        """What goal-level planning can do here, and what it refuses to claim.

        ``restored`` is the boot report — how many goals came back and what was
        skipped as unreadable — because "this restarted and could not read a goal"
        is something a caller has to be able to see rather than infer from silence.
        """
        status = dict(self.goals.status())
        status["enabled"] = bool(getattr(self, "_goal_planning_enabled", True))
        status["restored"] = dict(getattr(self, "_goal_restore_report", {}))
        status["defaults"] = dict(getattr(self, "_goal_defaults", {}))
        status["capabilities"] = [
            row.to_dict() for row in planning_capability_rows(self.goals)
        ]
        return status

    def goal_planning_goals(self) -> dict[str, Any]:
        """Every goal this session holds, and which have a selected plan."""
        return {
            "goals": [goal.to_dict() for goal in self.goals.goals()],
            "planned": [
                goal.goal_id
                for goal in self.goals.goals()
                if self.goals.selected(goal.goal_id) is not None
            ],
        }

    def goal_planning_view(self, goal_id: str) -> dict[str, Any]:
        """One goal with its decomposition, candidates, selected plan and run."""
        try:
            return dict(self.goals.view(goal_id))
        except KeyError as exc:
            raise KeyError(str(exc)) from exc

    def plan_goal(self, body: Mapping[str, Any]) -> dict[str, Any]:
        """Record a goal, decompose it, and plan it — without running anything.

        The body carries the request plus whatever the caller actually knows:
        ``success_conditions`` (each a ``{key, expected, description, required}``
        mapping — a condition with no ``expected`` is unmeasurable and is reported
        as such), ``initial_state``, ``constraints``, ``exclusions``,
        ``required_permissions``, the ``tasks`` to run (anything else is a 422),
        the budget ceilings, ``provenance`` and ``correlation_id``.

        An absent field stays absent: this method never invents a success
        condition, a constraint or a dependency the caller did not state, because a
        goal that silently gained a requirement would be planned against something
        nobody asked for.
        """
        request = str(body.get("request", "") or "").strip()
        if not request:
            raise ValueError("a goal needs a 'request'")
        raw_tasks = body.get("tasks")
        if (
            raw_tasks is None
            or not isinstance(raw_tasks, Sequence)
            or isinstance(raw_tasks, (str, bytes))
        ):
            raise ValueError(
                "a goal needs 'tasks': a list of task mappings, each with an 'id' "
                "and a 'title'"
            )
        tasks: list[Task] = []
        for item in raw_tasks:
            if not isinstance(item, Mapping):
                raise ValueError("every entry in 'tasks' must be a mapping")
            try:
                tasks.append(Task.from_mapping(item))
            except ValueError as exc:
                raise ValueError(f"task {item.get('id', '?')!r}: {exc}") from exc
        if not tasks:
            raise ValueError("a goal needs at least one task")

        defaults = dict(getattr(self, "_goal_defaults", {}))
        goal = self.goals.create(
            request,
            success_conditions=self._success_conditions(body),
            initial_state=self._mapping_field(body, "initial_state"),
            constraints=self._text_list(body, "constraints"),
            exclusions=self._text_list(body, "exclusions"),
            required_permissions=self._text_list(body, "required_permissions"),
            approval_conditions=self._text_list(body, "approval_conditions"),
            failure_conditions=self._text_list(body, "failure_conditions"),
            cancellation_conditions=self._text_list(body, "cancellation_conditions"),
            deadline_seconds=self._number_field(body, "deadline_seconds"),
            provenance=str(body.get("provenance", "") or ""),
            correlation_id=str(body.get("correlation_id", "") or ""),
            max_steps=self._int_field(body, "max_steps", defaults.get("max_steps")),
            max_replans=self._int_field(body, "max_replans", defaults.get("max_replans")),
            max_seconds=self._number_field(body, "max_seconds", defaults.get("max_seconds")),
        )
        report = self.goals.plan(goal.goal_id, tasks=tasks)
        payload = report.to_dict()
        payload["goal_id"] = goal.goal_id
        return payload

    async def execute_goal(
        self, goal_id: str, body: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Run a goal's SELECTED plan through the existing executor, gated per step.

        ``approved`` names the step ids a caller approved; nothing else runs a step
        that the action policy says needs a person. The response is the run record:
        the status, the per-step revalidations, the executor's own unverified steps,
        and the completion verdict — which is derived from the goal's success
        conditions against an observation, never from the steps simply ending.
        """
        payload = dict(body or {})
        approved = payload.get("approved")
        approved_ids = (
            tuple(str(item) for item in approved)
            if isinstance(approved, Sequence) and not isinstance(approved, (str, bytes))
            else ()
        )
        keys = payload.get("keys")
        observed_keys = (
            tuple(str(item) for item in keys)
            if isinstance(keys, Sequence) and not isinstance(keys, (str, bytes))
            else ()
        )
        # One approval set, two readers: the action policy asks it "may this run?"
        # and the executor's own confirmation callback asks it "is this step
        # authorized?". Registering the ids here for the duration of the run is
        # what keeps a step the caller approved from being refused a second time
        # by the executor — exactly the shape ``run_plan`` uses.
        previous = set(self.approved_plan_steps)
        self.approved_plan_steps = set(approved_ids)
        try:
            run = await self.goals.execute(goal_id, approved=approved_ids, keys=observed_keys)
        except KeyError as exc:
            raise KeyError(str(exc)) from exc
        finally:
            self.approved_plan_steps = previous
        return run.to_dict()

    def reassess_goal(self, goal_id: str) -> dict[str, Any]:
        """Whether a goal should be replanned, under its own ceiling."""
        try:
            decision = self.goals.reassess(goal_id)
        except KeyError as exc:
            raise KeyError(str(exc)) from exc
        return decision.to_dict()

    def cancel_goal(self, goal_id: str) -> dict[str, Any]:
        """Cancel a goal. Cancelling is not deleting: the record stays readable."""
        goal = self.goals.cancel(goal_id)
        if goal is None:
            raise KeyError(f"no goal with id {goal_id!r}")
        return goal.to_dict()

    # -- Phase 24: body readers (tolerant, and never inventing a value) -------

    def _success_conditions(self, body: Mapping[str, Any]) -> tuple[SuccessCondition, ...]:
        raw = body.get("success_conditions")
        if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
            return ()
        out: list[SuccessCondition] = []
        for item in raw:
            if not isinstance(item, Mapping):
                continue
            key = str(item.get("key", "") or "").strip()
            if not key:
                continue
            # ``expected`` is the canonical field; ``equals`` is accepted as the
            # same statement, and a condition with neither stays UNMEASURABLE
            # rather than defaulting to True.
            expected = item["expected"] if "expected" in item else item.get("equals")
            out.append(
                SuccessCondition(
                    key=key,
                    expected=expected,
                    description=str(item.get("description", "") or ""),
                    required=bool(item.get("required", True)),
                )
            )
        return tuple(out)

    @staticmethod
    def _text_list(body: Mapping[str, Any], key: str) -> tuple[str, ...]:
        raw = body.get(key)
        if isinstance(raw, str):
            return (raw,) if raw.strip() else ()
        if isinstance(raw, Sequence):
            return tuple(str(item) for item in raw if str(item).strip())
        return ()

    @staticmethod
    def _mapping_field(body: Mapping[str, Any], key: str) -> dict[str, Any]:
        raw = body.get(key)
        return dict(raw) if isinstance(raw, Mapping) else {}

    @staticmethod
    def _number_field(
        body: Mapping[str, Any], key: str, default: float | None = None
    ) -> float | None:
        if key not in body:
            return default
        value = body.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return default
        return float(value)

    @staticmethod
    def _int_field(
        body: Mapping[str, Any], key: str, default: int | None = None
    ) -> int | None:
        if key not in body:
            return default
        value = body.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            return default
        return int(value)

    # ── Phase 4: planning, executing and escalating ──────────────────────

    def plan_for(self, goal: str, *, decision: object | None = None) -> Plan:
        """The plan for a goal — from the compiler, with the old engine as fallback.

        The compiler produces steps that name a tool, an effect and a way to be
        checked. It is also deliberately conservative: a goal it cannot
        recognise still yields a reasoning step rather than an empty plan, and
        only a decision that says "ask first" produces a clarification.
        PlanningEngine remains the fallback for the plain "turn this sentence
        into ordered steps" path other callers use.
        """
        with self.intelligence.telemetry.stage("planning"):
            plan = self.plan_compiler.compile(goal, decision=decision)
        if plan.steps or plan.needs_clarification:
            self._announce_plan_created(plan)
            return plan
        legacy = self.planning.create_plan(goal)
        return self._announce_plan_created(
            Plan(
                goal=legacy.goal,
                steps=tuple(
                    PlanStep(
                        title=step.title,
                        description=step.description,
                        depends_on=step.depends_on,
                        id=step.id,
                    )
                    for step in legacy.steps
                ),
                needs_clarification=legacy.needs_clarification,
            )
        )

    def _announce_plan_created(self, plan: Plan) -> Plan:
        """Announce a plan the moment it exists, and hand it straight back.

        Returned rather than rebuilt so the announcement cannot become a second
        place a plan is made: what a watcher hears about IS what will run.
        """
        self._announce_soon(
            EventType.PLAN_CREATED,
            goal=plan.goal,
            steps=tuple(step.id for step in plan.steps),
            titles=tuple(step.title for step in plan.steps),
            needs_clarification=plan.needs_clarification,
        )
        return plan

    async def run_plan(self, goal: str, *, approved: Sequence[str] = ()) -> dict[str, Any]:
        """Run a goal through the whole agent loop, and report what happened.

        ``approved`` names the steps the caller has authorized. It is the ONLY
        way a step that needs confirmation may run: the loop cannot approve its
        own plan, and a step that was not named is denied rather than attempted.
        """
        self.approved_plan_steps = {str(step_id) for step_id in approved}
        try:
            run = await self.agent_loop.run(goal)
        finally:
            self.approved_plan_steps = set()
        return run.to_dict()

    async def _decide_for_agent(self, understood: Any) -> Decision:
        """The decision phase of the loop: the same engine the request path uses."""
        return await self.decision.decide_async(
            understood.intent,
            context=self.intelligence.context,
            environment=self._decision_environment(),
            strategy=understood.strategy,
        )

    def _plan_for_agent(self, goal: str, understood: Any, decision: Decision) -> Plan:
        """The plan phase: compile from the goal AND the decision about it."""
        return self.plan_for(goal, decision=decision)

    async def _escalate_plan_run(self, goal: str, plan: Plan, workflow: WorkflowResult) -> str:
        """Hand a failed run to the model when one is configured.

        Only reasoning problems reach here — a refusal does not, because no
        amount of thinking grants a permission a person declined. Without a
        model the escalation is reported as what it is rather than dressed up
        as an answer. The escalation joins the conversation on purpose: it is
        part of what the user asked for, and its outcome is theirs to see.
        """
        if not self.brain.model_configured:
            return _escalation_text(goal, workflow)
        # Discovery, not a dump: the model is shown the handful of tools that fit
        # THIS goal, chosen by the same retriever the planner consults.
        prompt = _escalation_prompt(goal, workflow, self.discovered_tools(goal))
        try:
            response = await self.brain.chat(BrainRequest(text=prompt, context=self.status()))
        except Exception as exc:  # a failed escalation is reported, never hidden
            detail = f"{type(exc).__name__}: {exc}"
            return f"{_escalation_text(goal, workflow)}\n(Model escalation failed: {detail})"
        return str(response.summary or _escalation_text(goal, workflow))

    def _tool_for_intent_name(self, name: str) -> str:
        """The registered tool for an intent NAME, for the plan compiler."""
        try:
            return self._tool_for_intent(IntentName(name))
        except ValueError:
            return ""

    # ── Phase 5: discovery, normalization, caching ────────────────────────

    def _register_read_only_tools(self) -> None:
        """Register the read-only introspection tools this build can really run.

        Until now the registry was empty on a default install, so the pipeline's
        later stages — validation, caching, normalization — had no path that
        exercised them in production even though each was tested in isolation.
        These three are the specification's own examples of work worth caching
        (OS information, hardware information, installed applications, system
        capabilities), backed by the readers this application already owns rather
        than by new machinery.

        All three return ONLY stable facts. ``machine_facts`` reports total memory and
        disk CAPACITY, never free space or uptime: a tool whose declared cache
        lifetime is ten minutes must not return a number that changes in one, or
        the cache becomes the lie it exists to avoid. Free space and uptime are
        live readings and stay with ``system_monitor``, which declares them
        volatile — this split is the whole reason the caching contract is worth
        having.
        """
        self.tools.register(
            FunctionTool(
                "machine_facts",
                ToolSchema(
                    "machine_facts",
                    "Report stable facts about this machine.",
                    parameters=(
                        ToolParameter("scope", "string", description="all|host|storage"),
                    ),
                ),
                self._machine_facts_payload,
            )
        )
        self.tools.register(
            FunctionTool(
                "capabilities",
                ToolSchema("capabilities", "List what this installation can do."),
                self._capabilities_payload,
            )
        )
        self.tools.register(
            FunctionTool(
                "installed_applications",
                ToolSchema(
                    "installed_applications",
                    "List the applications installed on this machine.",
                    parameters=(
                        ToolParameter(
                            "filter", "string", description="substring to match"
                        ),
                    ),
                ),
                self._installed_applications_payload,
            )
        )

    def _machine_facts_payload(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        """Stable machine facts, from the reader the metric path already uses."""
        scope = str(arguments.get("scope") or "all").strip().lower()
        # ``_hardware_status`` is a property, deliberately: the reader is created
        # once so CPU deltas have a baseline, and calling it would make a second
        # reader with no baseline. Getting that wrong is how the first version of
        # this tool failed with "'HardwareTelemetry' object is not callable".
        reader = self._hardware_status
        host = reader.host()
        payload: dict[str, Any] = {
            "scope": scope,
            "platform": host.get("platform", ""),
            "platform_release": host.get("platform_release", ""),
            "cpu_model": host.get("cpu_model", ""),
            "cpu_count": host.get("cpu_count"),
            "python": host.get("python", ""),
        }
        if scope in ("all", "memory"):
            memory = reader.memory()
            # Totals only. Used and available bytes move between calls, and this
            # result may be reused for ten minutes.
            payload["total_memory_bytes"] = memory.get("total_bytes")
            payload["memory_available"] = memory.get("available", False)
        if scope in ("all", "storage"):
            storage = reader.storage()
            payload["disk_total_bytes"] = storage.get("total_bytes")
            payload["disk_available"] = storage.get("available", False)
        return payload

    def _capabilities_payload(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        """The capability table, as the registry holds it."""
        del arguments
        entries = [
            {
                "capability": capability.capability,
                # A capability the routing table answers for has an intent; a
                # projected one (a tool, an action) has none, and "" is that
                # fact rather than an AttributeError.
                "intent": capability.intent.value if capability.intent is not None else "",
                "description": capability.description,
                "risk": capability.risk.value,
                "executor": capability.executor,
                "environments": list(capability.supported_environments),
            }
            for capability in self.intelligence.capabilities.all()
        ]
        return {"capabilities": entries, "count": len(entries)}

    def _installed_applications_payload(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        """The installed applications, from the index used to open them by name.

        The same index the desktop controller resolves "open <app>" against, so
        this answers with what can actually be launched rather than with a second
        opinion about it. Display names, not the casefolded keys the resolver
        matches on: a Start Menu shortcut and a registry ``App Paths`` entry both
        carry the real name in the file stem, so presenting it invents nothing.
        """
        from novacontrol.desktop.controller import _app_index

        needle = str(arguments.get("filter") or "").strip().casefold()
        index = _app_index()
        names: list[str] = []
        seen: set[str] = set()
        for key in sorted(index):
            display = Path(index[key]).stem or key
            folded = display.casefold()
            if folded in seen:
                continue
            seen.add(folded)
            if needle and needle not in folded:
                continue
            names.append(display)
        return {"applications": names, "count": len(names), "available": bool(index)}

    def discover_tools(self, query: str, *, limit: int = 3) -> list[dict[str, Any]]:
        """The tools that could carry this request, best first, with scores.

        The readout the specification's discovery stage exists for: a caller —
        a planner, a model escalation, a person reading the UI — gets a few
        candidates and the evidence for them instead of every tool definition.
        """
        with self.intelligence.telemetry.stage("tool_selection"):
            matches = self.tool_retriever.search(query, limit=limit)
        return [match.to_dict() for match in matches]

    def discovered_tools(self, query: str, *, limit: int = 3) -> tuple[dict[str, Any], ...]:
        """The same shortlist in the compact shape a prompt may carry."""
        names = self.tool_retriever.prompt_tools(query, limit=limit)
        return tool_descriptions(self.tool_catalog, names)

    def models_status(self) -> dict[str, Any]:
        """The model layer's readout, with NO runtime probe.

        Deliberately probe-free: this travels in every BrainRequest context (see
        :meth:`status`), so it reports what is already known — the capability
        table with each row's provenance, the lifecycle policy, and the
        selections and loads that have happened. The MEASURED figures (resident
        models, free RAM, GPU/NPU) live in :meth:`model_status` and
        ``/intelligence``, where the probe can run off the event loop.
        """
        manager = self.model_manager
        return {
            "provider": manager.provider_name(),
            "keep_alive": manager.keep_alive.to_dict(),
            "headroom_bytes": manager.headroom_bytes,
            "registry": manager.registry_report(),
            "telemetry": manager.telemetry.to_dict(),
            "active_tasks": list(manager.active_models()),
            "routing": {
                "providers": len(self.model_router.providers.all()),
                "models": len(self.model_router.endpoints()),
                "policy": self.model_router.status()["policy"],
            },
        }

    def tools_status(self) -> dict[str, Any]:
        """What the tool layer knows, what it found, and what it reused."""
        return {
            "catalog": {
                "tools": len(self.tool_catalog),
                "registered": len(self.tool_catalog.registered()),
                "categories": self.tool_catalog.categories(),
            },
            "discovery": self.tool_retriever.to_dict(),
            "cache": self.tool_executor.cache_report(),
        }

    def _confirm_plan_step(self, step: PlanStep) -> bool:
        """Is this step authorized? Only an explicit approval from the caller counts."""
        return step.id in self.approved_plan_steps

    async def _run_plan_step(self, step: PlanStep, context: StepContext) -> dict[str, Any]:
        """Carry out one plan step, or refuse to pretend it was carried out.

        The deterministic work this application can genuinely perform is handled
        here by action name. Everything else goes to the tool registry through
        the approval-gated executor; a step naming a tool this installation does
        not have RAISES, which the recovery advisor turns into an escalation,
        because a plan that quietly reports success for a step nobody ran is the
        exact failure this layer exists to prevent.
        """
        # Phase 14.3: the ONE place allow_external_tools applies — a step whose
        # tool declares an external side effect. Asked here, in the single step
        # runner every plan goes through, rather than beside each tool.
        # PrivacyDenied is a PermissionError, so the executor records a DENIED
        # step (not a failed one) and recovery does not retry it.
        tool_name = str(getattr(step, "tool", "") or "")
        declaration = self.risk.declared_for(tool_name) if tool_name else None
        if declaration is not None and declaration.external_side_effect:
            self.privacy.require(PrivacyAction.EXTERNAL_TOOL)
        action = step.action
        if action.startswith("read_"):
            return self._read_metric_step(step)
        if action == "collect_output":
            return _collect_step_output(step, context)
        if action == "analyze_result":
            return _analyze_step_output(step, context)
        if action == "summarize_result":
            return _summarize_step_output(step, context)
        if action in ("run_command", "run_tests"):
            return await self._run_command_step(step, context)
        if action == "locate_project":
            return await self._locate_project_step(step)
        # Phase 13: scheduling IS a plan action. The step stores the request and
        # its schedule; the engine runs it later through this same path.
        if action in ("schedule_task", "create_automation"):
            return await self._schedule_automation_step(step)
        if action == "run_automation":
            return await self._run_automation_step(step)
        # Phase 25: an environment input goes to the ONE door that may send one.
        # It is deliberately LAST in this table rather than early: every check
        # above it (the privacy gate on an external tool, the approval gate on a
        # command) still runs first, and this branch only decides that the input
        # is the manager's to send.
        if action == ENVIRONMENT_INPUT:
            return dict(await self.embodied.execute_step(step, context))
        if action == "reason":
            raise RuntimeError(
                f"No executor carries reasoning locally, so step {step.id!r} "
                "needs escalation."
            )
        return await self._dispatch_plan_step(step)

    def _read_metric_step(self, step: PlanStep) -> dict[str, Any]:
        """A live reading from this machine — never from a model."""
        intent = str(step.parameters.get("metric") or "system_status")
        reader = self._hardware_status
        metric_name = _READER_FOR_INTENT.get(intent)
        names = (metric_name,) if metric_name else _STATUS_METRICS["system_status"]
        readings = {name: getattr(reader, name)() for name in names}
        kind = intent if intent in _STATUS_METRICS else "system_status"
        message = _status_message(kind, names, readings)
        return {"summary": message, "message": message, "metrics": readings, "kind": kind}

    async def _locate_project_step(self, step: PlanStep) -> dict[str, Any]:
        """Find a named project on disk, in bounded places, off the event loop."""
        project = str(step.parameters.get("project") or "").strip()
        if not project:
            raise RuntimeError("No project name was given, so there is nothing to locate.")
        found = await asyncio.to_thread(_find_project_directory, project)
        if found is None:
            raise RuntimeError(f"No directory matching {project!r} was found in the usual places.")
        return {"path": found, "summary": f"Found {project} at {found}."}

    async def _run_command_step(self, step: PlanStep, context: StepContext) -> dict[str, Any]:
        """Run a command a plan asked for — only with the caller's approval.

        A step that runs a command runs code nobody reviewed line by line, so it
        is gated exactly like this application's other privileged work: the
        caller names the step in ``run_plan(approved=...)`` or it is refused.
        The check lives HERE as well as in the executor order, because a step
        handler is the last place that can decline to start a process — with no
        approval there is nothing to explain away afterwards.
        """
        if not self._confirm_plan_step(step):
            raise PermissionError(
                f"{step.title} runs a command and needs explicit approval; "
                "approve this step to let it run."
            )
        located = str(context.output_of(("locate-project",)).get("path") or "").strip()
        if step.action == "run_tests":
            if not located or not Path(located).is_dir():
                raise RuntimeError("No project directory was located, so there is no suite to run.")
            runner = _test_argv(located, str(step.parameters.get("scope") or "tests"))
            if runner is None:
                raise RuntimeError(
                    f"No test runner I recognise was found in {located}, so nothing was run."
                )
            argv, label = runner
            cwd = located
            timeout = _TEST_TIMEOUT_SECONDS
        else:
            command = str(step.parameters.get("command") or "").strip()
            if not command:
                raise RuntimeError("No command text was given for this step.")
            argv = _argv_for_command(command)
            if not argv:
                raise RuntimeError("The command was empty once split into arguments.")
            label = command
            cwd = located if located and Path(located).is_dir() else str(Path.cwd())
            timeout = _COMMAND_TIMEOUT_SECONDS
        exit_code, stdout, stderr = await _run_approved_process(argv, cwd=cwd, timeout=timeout)
        if step.action == "run_tests":
            # The project context reports what the tests actually said, and this
            # is the one place a suite runs under this application's control.
            self._note_test_run(label, exit_code, stdout)
        return {
            "command": label,
            "argv": list(argv),
            "cwd": cwd,
            "exit_code": exit_code,
            "stdout": stdout,
            "stderr": stderr,
            "summary": f"'{label}' finished with exit code {exit_code}.",
        }

    async def _dispatch_plan_step(self, step: PlanStep) -> dict[str, Any]:
        """Send a step to its tool — through the executor that owns approvals."""
        if not step.tool:
            raise RuntimeError(
                f"No executor is registered for action {step.action!r}, so it cannot run."
            )
        try:
            self.tools.get(step.tool)
        except KeyError as exc:
            raise RuntimeError(
                f"Tool {step.tool!r} is not registered on this installation."
            ) from exc
        with self.intelligence.telemetry.stage("tool_execution"):
            result = await self.tool_executor.execute(
                ToolRequest(
                    tool_name=step.tool,
                    arguments=dict(step.parameters),
                    reason=step.description,
                )
            )
        if result.status is ToolStatus.DENIED:
            raise PermissionError(result.error or f"Tool {step.tool!r} was not approved.")
        if result.status is ToolStatus.FAILED:
            raise RuntimeError(result.error or f"Tool {step.tool!r} failed.")
        return dict(result.output)

    # ── Phase 13: scheduled automations and the audit trail ─────────────────

    def _automation_event(self, type_: EventType | str, **payload: Any) -> None:
        """Publish a scheduling event from the engine's synchronous seams.

        Wired to ``_announce_soon`` because the engine's state changes (a task was
        created, approved, cancelled) are synchronous: the payload is validated
        here, where a mistake would be, and the publish is scheduled on the
        running loop when there is one.
        """
        self._announce_soon(type_, **payload)

    def _audit_retention(self) -> RetentionPolicy:
        """The operator's retention choice, as the logger's policy."""
        stored = self.settings.settings
        return RetentionPolicy(
            retention_days=int(stored.audit_retention_days),
            max_records=int(stored.audit_max_records),
            redact_sensitive=bool(stored.audit_redact_sensitive),
            local_only=True,
        )

    def apply_audit_settings(self) -> dict[str, Any]:
        """Re-read the retention policy after the operator changed it."""
        self.audit.retention = self._audit_retention()
        self.audit.redactor.enabled = bool(self.audit.retention.redact_sensitive)
        return self.audit.report()

    def _condition_from_request(self, request: str) -> tuple[AutomationCondition, str]:
        """A condition the request states in words, and the request without it.

        Read from the STORED request rather than during routing, because the
        condition belongs to the automation and not to the sentence that created
        it. Only two conditions are recognised, and only when stated literally —
        anything cleverer would be a second parser to keep in step with the first.
        """
        text = str(request or "")
        if _TESTS_CONDITION.search(text):
            remaining = _tidy_request(_TESTS_CONDITION.sub(" ", text))
            return (
                AutomationCondition(ConditionKind.TESTS_PASS),
                remaining or text,
            )
        path = _PATH_CONDITION.search(text)
        if path is not None:
            target = path.group(2).strip()
            remaining = _tidy_request(_PATH_CONDITION.sub(" ", text))
            return (
                AutomationCondition(ConditionKind.PATH_EXISTS, target),
                remaining or text,
            )
        return AutomationCondition(), text

    def _evaluate_automation_condition(
        self, condition: AutomationCondition
    ) -> tuple[bool, str]:
        """Whether a conditional automation's condition is met RIGHT NOW.

        Both checks read something that already exists rather than inventing a
        fact: a path on disk, and the outcome of the last test suite this
        application actually ran. ``TESTS_PASS`` is deliberately strict — with no
        recorded run there is no pass, so a conditional task waits for evidence
        instead of firing on an assumption.
        """
        if condition.kind is ConditionKind.PATH_EXISTS:
            target = condition.argument.strip()
            if not target:
                return False, "the condition names no path, so there is nothing to check"
            path = Path(target).expanduser()
            if path.exists():
                return True, f"{path} exists"
            return False, f"{path} does not exist"
        if condition.kind is ConditionKind.TESTS_PASS:
            recorded = self._last_test_run
            if not recorded:
                return False, (
                    "no test run is recorded on this machine, so there is no pass to "
                    "condition on"
                )
            if "FAILED" in recorded:
                return False, f"the last test run did not pass ({recorded})"
            return True, f"the last test run passed ({recorded})"
        return True, "no condition"

    async def _schedule_automation_step(self, step: PlanStep) -> dict[str, Any]:
        """Store a scheduling request as an automation — or refuse with the reason.

        Nothing is executed here except the STORING of the request. Running it is
        the engine's job later, through this same request path and behind the
        same permission layer. The step carries the sentence the person said, so
        the schedule is read from their words rather than from parameters a caller
        assembled.
        """
        request = str(step.parameters.get("request") or "").strip()
        if not request:
            raise RuntimeError("No request was given, so there is nothing to schedule.")
        schedule = parse_schedule(request)
        if schedule is None:
            raise RuntimeError(
                "That request states no time I can read, so nothing was scheduled: "
                'say when it should run ("at 6 PM", "every Monday at 9", "in 10 minutes").'
            )
        condition, inner = self._condition_from_request(strip_schedule(request) or request)
        approved = self._confirm_plan_step(step)
        task = self.automation_engine.create(
            inner,
            schedule=schedule,
            name=_automation_name(inner),
            condition=condition,
            permissions=(AUTOMATION_RUN_SCOPE,),
            requires_approval=True,
            approved=approved,
            approved_by="plan-step" if approved else "",
            metadata={"requested_as": request, "plan_step": step.id},
        )
        self.persist()
        next_run = task.next_run_at.isoformat() if task.next_run_at else "never"
        return {
            **task.to_dict(),
            "summary": (
                f"Automation {task.id} stored ({schedule.describe()}), next run {next_run}."
                + ("" if approved else " It waits for approval before it runs.")
            ),
        }

    async def _run_automation_step(self, step: PlanStep) -> dict[str, Any]:
        """Run a STORED automation by name, under the same permission gate.

        A manual run is not an approval: the engine checks the same
        ``automation.run`` scope a due run is checked with, so "run my backup"
        cannot do what the schedule itself would refuse to do.
        """
        request = str(step.parameters.get("request") or "").strip()
        matches = self.automation_engine.find(request)
        if not matches:
            raise RuntimeError(f"No stored automation matches {request!r}.")
        if len(matches) > 1:
            listed = "; ".join(
                f"{match.name or match.request} ({match.id})" for match in matches[:5]
            )
            raise RuntimeError(
                f"{len(matches)} automations match {request!r}: {listed}. Name one."
            )
        task = matches[0]
        run = await self.automation_engine.run_now(task.id, self._run_automation_task)
        self.persist()
        return {
            **run.to_dict(),
            "automation_id": task.id,
            "summary": f"Automation {task.id} ran: {run.status.value}"
            + (f" \u2014 {run.detail}" if run.detail else ""),
        }

    async def _run_automation_task(self, task: AutomationTask) -> AutomationOutcome:
        """Run ONE scheduled request by handing it to the ordinary request path.

        This is the phase's central promise made mechanical: a scheduled task is
        not carried out by the scheduler, it is carried out by ``handle_request``
        — the same intent detection, decision, planning, tool selection,
        permission gate, execution and verification a typed sentence goes
        through. Two things are added here, and nothing else: a loop guard, and
        the automation id the audit row is filed under.
        """
        if parse_schedule(task.request) is not None:
            return AutomationOutcome(
                status=AutomationRunStatus.SKIPPED,
                detail=(
                    f"the stored request still states a schedule ({task.request!r}), so "
                    "running it would create another automation"
                ),
            )
        token = _CURRENT_AUTOMATION.set(task.id)
        try:
            response = await self.handle_request(task.request)
        except Exception as exc:
            return AutomationOutcome(
                status=AutomationRunStatus.FAILED,
                detail=f"{type(exc).__name__}: {exc}",
                failure_kind=type(exc).__name__,
            )
        finally:
            _CURRENT_AUTOMATION.reset(token)
        data = response.payload if isinstance(response.payload, Mapping) else {}
        state = data.get("state")
        state = state if isinstance(state, Mapping) else {}
        outcomes = state.get("steps")
        failures = [
            str(row.get("error", {}).get("message") or row.get("status"))
            for row in (outcomes or {}).values()
            if isinstance(row, Mapping) and str(row.get("status")) == "failed"
        ]
        verified = bool(state.get("verified", False))
        if failures:
            return AutomationOutcome(
                status=AutomationRunStatus.FAILED,
                detail="; ".join(failures)[:300],
                verified=verified,
                failure_kind="step_failed",
            )
        return AutomationOutcome(
            status=AutomationRunStatus.COMPLETED,
            detail=str(response.summary)[:300],
            verified=verified,
        )

    # -- automation surfaces ---------------------------------------------------

    def automation_enabled(self) -> bool:
        """Whether scheduled work is policed at all in this installation."""
        return bool(self.settings.settings.automation_enabled and self.config.automation.enabled)

    def automation_status(self) -> dict[str, Any]:
        ticker = self._automation_ticker
        return {
            "enabled": self.automation_enabled(),
            "tick_seconds": float(self.config.automation.tick_seconds),
            "ticks": self._automation_ticks,
            "running": bool(ticker is not None and not ticker.done()),
            "engine": self.automation_engine.report(),
            "tasks": [task.to_dict() for task in self.automation_engine.tasks()],
        }

    def automation_tasks(self) -> list[dict[str, Any]]:
        return [task.to_dict() for task in self.automation_engine.tasks()]

    def schedule_automation(
        self,
        request: str,
        *,
        name: str = "",
        condition: AutomationCondition | None = None,
        schedule: Schedule | None = None,
        authorize: bool = False,
    ) -> dict[str, Any]:
        """Store a scheduled request without waiting for a plan to be built.

        The headless twin of the plan step, for callers that already have the
        request and the schedule (the CLI, the API, a test). Approval still has
        to be explicit: ``authorize=True`` is a caller stating it has one, and
        without it the task is stored pending and armed by ``approve_automation``.
        """
        text = str(request or "").strip()
        if not text:
            raise ValueError("Describe what should run before scheduling it.")
        stated = schedule or parse_schedule(text)
        if stated is None:
            raise ValueError(
                'No schedule was given or stated, so nothing was scheduled: say when it '
                'should run ("at 6 PM", "every Monday at 9", "in 10 minutes").'
            )
        read_condition, inner = self._condition_from_request(strip_schedule(text) or text)
        task = self.automation_engine.create(
            inner,
            schedule=stated,
            name=name or _automation_name(inner),
            condition=condition or read_condition,
            permissions=(AUTOMATION_RUN_SCOPE,),
            requires_approval=not authorize,
            approved=authorize,
            approved_by="caller" if authorize else "",
            metadata={"requested_as": text},
        )
        self.persist()
        return task.to_dict()

    def approve_automation(self, automation_id: str, *, by: str = "operator") -> dict[str, Any]:
        task = self.automation_engine.approve(automation_id, by=by)
        self.persist()
        return task.to_dict()

    def cancel_automation(self, automation_id: str) -> dict[str, Any]:
        task = self.automation_engine.cancel(automation_id)
        self.persist()
        return task.to_dict()

    def enable_automation(self, automation_id: str) -> dict[str, Any]:
        task = self.automation_engine.enable(automation_id)
        self.persist()
        return task.to_dict()

    def disable_automation(self, automation_id: str) -> dict[str, Any]:
        task = self.automation_engine.disable(automation_id)
        self.persist()
        return task.to_dict()

    async def run_automation(self, automation_id: str) -> dict[str, Any]:
        """Run one stored automation NOW, under the same gate a due run gets."""
        run = await self.automation_engine.run_now(automation_id, self._run_automation_task)
        self.persist()
        return {"automation_id": automation_id, **run.to_dict()}

    async def run_due_automations(self, *, now: datetime | None = None) -> list[dict[str, Any]]:
        """Run everything that is due. The ticker's body, and a public seam."""
        if not self.automation_enabled():
            return []
        runs = await self.automation_engine.run_due(self._run_automation_task, now=now)
        if runs:
            self.persist()
        return [run.to_dict() for run in runs]

    def _start_automation_ticker(self) -> None:
        """Start the background tick when the runtime starts. Idempotent."""
        if self._automation_ticker is not None and not self._automation_ticker.done():
            return
        if not self.automation_enabled():
            return
        self._automation_ticker = asyncio.get_running_loop().create_task(
            self._automation_loop()
        )

    def _stop_automation_ticker(self) -> None:
        ticker = self._automation_ticker
        self._automation_ticker = None
        if ticker is not None and not ticker.done():
            ticker.cancel()

    def product_autonomy_enabled(self) -> bool:
        """Whether the local product pipeline ticks on its own."""
        return bool(self.config.product_autonomy.enabled)

    def _start_product_autonomy_ticker(self) -> None:
        """Start the product tick when the runtime starts. Idempotent."""
        if self._product_autonomy_ticker is not None and not self._product_autonomy_ticker.done():
            return
        if not self.product_autonomy_enabled():
            return
        self._product_service_autonomy_state("running")
        self._product_autonomy_ticker = asyncio.get_running_loop().create_task(
            self._product_autonomy_loop()
        )

    def _stop_product_autonomy_ticker(self) -> None:
        ticker = self._product_autonomy_ticker
        self._product_autonomy_ticker = None
        if ticker is not None and not ticker.done():
            ticker.cancel()
        self._product_service_autonomy_state("stopped")

    def _product_service_autonomy_state(self, state: str) -> None:
        service = getattr(self, "product_pipeline", None)
        if service is None:
            return
        if state == "running":
            service.start_autonomy()
        else:
            service.stop_autonomy()

    async def _product_autonomy_loop(self) -> None:
        """Sleep, then tick: never tick at boot, so a restart is not a burst."""
        interval = float(self.config.product_autonomy.tick_seconds)
        while True:
            await asyncio.sleep(interval)
            service = getattr(self, "product_pipeline", None)
            if service is None:
                continue
            try:
                await service.autonomous_tick()
            except asyncio.CancelledError:
                raise
            except Exception:  # one broken product must not kill the tick
                continue

    async def _automation_loop(self) -> None:
        """Sleep, then tick — never tick at boot, so a restart is not a burst."""
        interval = float(self.config.automation.tick_seconds)
        while True:
            await asyncio.sleep(interval)
            await self._automation_tick()

    async def _automation_tick(self, *, now: datetime | None = None) -> list[dict[str, Any]]:
        """One tick: run what is due, and never let a failure stop the loop."""
        self._automation_ticks += 1
        try:
            return await self.run_due_automations(now=now)
        except asyncio.CancelledError:
            raise
        except Exception:  # one broken automation must not kill the scheduler
            return []

    # ── Phase 31: transferable, general-purpose skills ─────────────────────

    def _personal_event(self, type_: EventType | str, **payload: Any) -> None:
        """Publish a personal-knowledge event from the service's sync seams."""
        self._announce_soon(type_, **payload)

    def _skills_event(self, type_: EventType | str, **payload: Any) -> None:
        """Publish a skill-lifecycle event from the service's sync seams."""
        self._announce_soon(type_, **payload)

    def _skill_device_outcome(
        self, result: Mapping[str, Any], label: str
    ) -> StepOutcome:
        """Read a desktop/browser execution result as a verified step outcome.

        A device run is verified only when it reported at least one executed
        action and EVERY action completed. A plan that never ran, or one whose
        actions reported waiting/denied/failed, is not a success.
        """
        rows = [
            row
            for row in (result.get("execution_results") or ())
            if isinstance(row, Mapping)
        ]
        summary = str(result.get("summary") or "")[:300]
        if not rows:
            return StepOutcome(
                False,
                detail=summary,
                error=(
                    str(result.get("error") or "")
                    or f"{label} reported no executed action"
                ),
            )
        failures = [
            str(row.get("error") or row.get("status") or "failed")
            for row in rows
            if str(row.get("status")) != "completed"
        ]
        evidence = tuple(
            str((row.get("output") or {}).get("summary") or row.get("status"))[:200]
            for row in rows
        )
        return StepOutcome(
            verified=not failures,
            detail=summary or "device actions completed",
            evidence=evidence[:5],
            error="; ".join(failures)[:300],
        )

    async def _execute_skill_step(
        self,
        step: SkillStep,
        inputs: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> StepOutcome | None:
        """Carry out one skill step through the application's existing paths.

        This is deliberately a ROUTER, not a second engine. A tool step goes
        through the approval-gated ToolExecutor; a request or verification step
        goes through ``handle_request`` (intent → decision → plan → permission →
        execution → verification); a desktop/browser step goes through the SAME
        plan-then-token execution path a typed command uses; an agent step goes
        through the existing research/developer pipelines. A step whose route
        cannot be established is refused rather than reported as done.
        """
        rendered = step.render(inputs)
        if step.kind is SkillStepKind.TOOL and step.tool:
            try:
                registered = self.tools.get(step.tool)
            except KeyError:
                return StepOutcome(
                    False,
                    detail=rendered,
                    error=f"Tool {step.tool!r} is not registered on this installation",
                )
            arguments = {
                parameter.name: inputs[parameter.name]
                for parameter in registered.schema.parameters
                if parameter.name in inputs
            }
            tool_result = await self.tool_executor.execute(
                ToolRequest(
                    tool_name=step.tool,
                    arguments=arguments,
                    reason=rendered,
                )
            )
            verified = tool_result.status is ToolStatus.COMPLETED
            return StepOutcome(
                verified=verified,
                detail=f"{step.tool}: {tool_result.status.value}",
                evidence=(rendered,) if verified else (),
                error=(tool_result.error or "") if not verified else "",
                # Declared skill outputs are bound from this data. Only keys the
                # skill declares are carried by SkillService, so a tool's full
                # payload does not leak into a composed workflow by accident.
                data=dict(tool_result.output) if isinstance(tool_result.output, Mapping) else {},
            )
        if step.kind is SkillStepKind.AGENT:
            tool = (step.tool or "research").strip().lower()
            if tool in ("research", "researcher", "research-agent"):
                report = await self.research_task(rendered)
                sources = tuple(str(item) for item in (report.get("sources") or ()))
                overview = str(
                    report.get("overview") or report.get("summary") or ""
                )
                verified = bool(sources) and bool(overview)
                return StepOutcome(
                    verified,
                    detail=overview[:300],
                    evidence=sources[:5] if verified else (),
                    error="" if verified else "the research report carried no sourced evidence",
                    data=(
                        {"overview": overview, "sources": list(sources)}
                        if verified
                        else {}
                    ),
                )
            if tool in ("developer", "coding", "developer-agent", "coding-agent"):
                developer_result = await self.developer_task(rendered, authorize=False)
                status = str(developer_result.get("status", ""))
                verified = status in ("completed", "passed", "success", "verified")
                detail = str(developer_result.get("summary") or status)[:300]
                return StepOutcome(
                    verified,
                    detail=detail,
                    evidence=(detail,) if verified and detail else (),
                    error="" if verified else f"the developer pipeline reported {status or 'no status'}",
                    data={"summary": detail} if verified and detail else {},
                )
            return StepOutcome(
                False,
                error=f"agent kind {step.tool!r} is not a skill step this build can run",
            )
        if step.kind is SkillStepKind.DESKTOP:
            if not bool(context.get("approved")):
                # ``None`` is the service's "approval before any step ran"
                # signal: it records a checkpoint and waits instead of
                # counting an unstarted action as a failure.
                return None
            plan = self.plan_desktop_command(rendered)
            token = str((plan.get("approval") or {}).get("token") or "")
            if not token:
                return StepOutcome(False, error="the desktop plan produced no approval token")
            desktop_result = await self.execute_desktop_command(
                rendered, approval_token=token
            )
            return self._skill_device_outcome(desktop_result, "desktop plan")
        if step.kind is SkillStepKind.BROWSER:
            if not bool(context.get("approved")):
                return None
            plan = self.plan_browser_command(rendered)
            token = str((plan.get("approval") or {}).get("token") or "")
            if not token:
                return StepOutcome(False, error="the browser plan produced no approval token")
            browser_result = await self.execute_browser_command(
                rendered, approval_token=token
            )
            return self._skill_device_outcome(browser_result, "browser plan")
        # A request, or a verification with no independently registered tool,
        # travels the ordinary request pipeline. Its own verifier decides.
        try:
            response = await self.handle_request(rendered)
        except Exception as exc:
            return StepOutcome(
                False, error=f"{type(exc).__name__}: {exc}"
            )
        payload = response.payload if isinstance(response.payload, Mapping) else {}
        state = payload.get("state")
        state = state if isinstance(state, Mapping) else {}
        status = str(payload.get("status", ""))
        summary = str(getattr(response, "summary", "") or "")[:300]
        if status in ("waiting_for_approval", "not_an_action") or payload.get("approval"):
            return StepOutcome(
                False,
                detail=summary,
                error="the request pipeline needs approval before this step can verify",
            )
        verified = bool(state.get("verified", False)) or status == "completed"
        if getattr(response, "route", "") == "explore":
            verified = verified or (
                bool(payload.get("overview")) and bool(payload.get("sources"))
            )
        return StepOutcome(
            verified,
            detail=summary,
            evidence=(summary,) if verified and summary else (),
            error="" if verified else "the request pipeline did not verify this step",
        )

    # ── Phase 30: persistent objectives and personal operations ─────────────

    def _operations_event(self, type_: EventType | str, **payload: Any) -> None:
        """Publish an operations event from the service's synchronous seams.

        The payload is validated HERE, where the mistake would be, exactly like
        the scheduling events beside it.
        """
        self._announce_soon(type_, **payload)

    async def _execute_operation_task(self, task: OperationTask) -> TaskOutcome:
        """Run one objective task through the application's ordinary pipeline.

        There is no second execution path: the instruction travels intent →
        decision → plan → tool selection → permission → execution → verification,
        exactly like a typed sentence. Two things are added: a loop guard (an
        instruction that still states a schedule would create an automation
        instead of doing the work), and the strict reading of the pipeline's own
        verdict — a task is verified only when the pipeline says so, or when it
        reports a completed agent run or a sourced research report. Anything
        else is an unverified run, which the service records as a failure.
        """
        if parse_schedule(task.instruction) is not None:
            return TaskOutcome(
                verified=False,
                error=(
                    "the instruction still states a schedule, so running it would "
                    "create an automation instead of doing the work"
                ),
            )
        agent = task.agent.strip().lower()
        if agent:
            delegated = await self._delegate_operation_task(task, agent)
            if delegated is not None:
                return delegated
        try:
            response = await self.handle_request(task.instruction)
        except Exception as exc:  # a pipeline that raised is an unverified run
            return TaskOutcome(
                verified=False, error=f"{type(exc).__name__}: {exc}"
            )
        payload = response.payload if isinstance(response.payload, Mapping) else {}
        state = payload.get("state")
        state = state if isinstance(state, Mapping) else {}
        status = str(payload.get("status", ""))
        route = str(getattr(response, "route", "") or "")
        summary = str(getattr(response, "summary", "") or "")
        if status in ("waiting_for_approval", "not_an_action") or payload.get("approval"):
            if task.approved:
                executed = await self._run_approved_operation_plan(
                    task, route=route, payload=payload
                )
                if executed is not None:
                    return executed
            return TaskOutcome(
                verified=False,
                needs_approval=True,
                detail=summary[:300] or "the action needs approval before it can run",
            )
        failures = [
            str(row.get("error", {}).get("message") or row.get("status"))
            for row in (state.get("steps") or {}).values()
            if isinstance(row, Mapping) and str(row.get("status")) == "failed"
        ]
        verified = bool(state.get("verified", False)) or status == "completed"
        if route == "explore":
            verified = verified or bool(payload.get("overview")) and bool(
                payload.get("sources")
            )
        if failures:
            return TaskOutcome(
                verified=False,
                detail=summary[:300],
                error="; ".join(failures)[:300],
            )
        return TaskOutcome(
            verified=verified,
            detail=summary[:300],
            evidence=(summary[:300],) if verified and summary else (),
            # A verified pipeline PASS covers the instruction as a whole, so the
            # declared steps it names are recorded as verified by that verdict.
            steps=tuple(task.steps) if verified else (),
        )

    async def _run_operation_pipeline(self, task: OperationTask) -> TaskOutcome:
        """Policy B: launch one objective's live agent pipeline.

        The collaboration engine is the Phase 28 execution surface already used
        by `/collaboration/run`; this method does not add a second planner or a
        second agent runner. Authorization is the task's own approval state — a
        task that was never approved reaches the engine as ``authorize=False``,
        so a plan that writes or executes is refused there and the objective
        records a FAILED (unverified) attempt instead of a completion.
        """
        goal = str(task.instruction).strip()
        if not goal:
            return TaskOutcome(verified=False, error="the pipeline task states no objective")
        try:
            run = await self.collaboration.run(
                goal,
                authorize=bool(task.approved),
                # The task id is the idempotency key: a retried attempt returns
                # the earlier collaboration task instead of launching a second
                # live run of the same work.
                idempotency_key=f"objective:{task.id}",
                source="operations",
            )
        except Exception as exc:  # a pipeline that raised is an unverified run
            return TaskOutcome(
                verified=False,
                detail=f"{type(exc).__name__}: {exc}",
                error=f"{type(exc).__name__}: {exc}",
            )
        status = run.status
        # A collaboration is verified only when the engine says COMPLETED; a
        # PARTIAL or DECLINED run is recorded as an unverified attempt.
        if status.value == "completed":
            summary = f"collaboration {run.id} completed ({run.mode.value})"
            return TaskOutcome(
                verified=True,
                detail=summary,
                evidence=(f"collaboration:{run.id}", summary),
                steps=tuple(task.steps),
            )
        reason = run.error or f"the pipeline ended {status.value}"
        return TaskOutcome(
            verified=False,
            detail=(f"collaboration {run.id}: {reason}")[:300],
            error=str(reason)[:300],
        )

    async def _run_approved_operation_plan(
        self,
        task: OperationTask,
        *,
        route: str,
        payload: Mapping[str, Any],
    ) -> TaskOutcome | None:
        """Execute a plan whose approval the TASK already carries.

        A plan endpoint mints a single-use token because a typed command needs a
        person to approve it. An operation task can BE that approval: the service
        only reaches this executor after its autonomy and permission checks, and
        a sensitive task only after its own recorded approval. The task then
        consumes the token it just minted through the SAME public executor a
        person's Approve button uses — no second execution path and no bypass.

        Returns ``None`` when there is nothing to execute (no token, or a route
        with no approved-plan executor), so the caller keeps its honest
        ``needs_approval`` answer. Verification is the controller's: every
        action must report ``completed``, which for an app launch means the
        window actually appeared, not that a keystroke was sent.
        """
        approval = payload.get("approval")
        token = str(approval.get("token") or "") if isinstance(approval, Mapping) else ""
        if not token:
            return None
        executors = {
            "desktop_automation": getattr(self, "execute_desktop_command", None),
            "browser_automation": getattr(self, "execute_browser_command", None),
        }
        executor = executors.get(route)
        if executor is None:
            return None
        try:
            executed = await executor(task.instruction, approval_token=token)
        except Exception as exc:  # a refused or failed execution is unverified
            return TaskOutcome(
                verified=False, error=f"{type(exc).__name__}: {exc}"
            )
        rows = [
            row
            for row in (executed.get("execution_results") or [])
            if isinstance(row, Mapping)
        ]
        if not rows:
            return TaskOutcome(
                verified=False,
                error="the approved plan reported no executed action",
            )
        failures = [
            f"{row.get('status')}: {row.get('error') or row.get('output')}"
            for row in rows
            if str(row.get("status")) != "completed"
        ]
        if failures:
            return TaskOutcome(verified=False, error="; ".join(failures)[:400])
        evidence = tuple(
            str((row.get("output") or {}).get("summary") or row.get("status"))[:200]
            for row in rows
        )
        return TaskOutcome(
            verified=True,
            detail=str(executed.get("summary") or "")[:300],
            evidence=evidence[:5],
            steps=tuple(task.steps),
        )

    async def _delegate_operation_task(
        self, task: OperationTask, agent: str
    ) -> TaskOutcome | None:
        """Dispatch a task to a SPECIALIST agent (Phase 28), or return ``None``.

        This chooses which existing pipeline carries the work out; it does not
        start a second one. The specialist's own verifier decides whether it
        passed, and the operations service folds that verdict back into the SAME
        task record — which is what keeps one objective one coherent state. A
        write that the developer pipeline refuses comes back as needing
        approval, never as a completed task.
        """
        if agent.startswith("skill:"):
            skill_id = task.agent.split(":", 1)[1].strip()
            if not skill_id:
                return TaskOutcome(
                    verified=False,
                    error="agent 'skill:' names no skill id",
                )
            metadata = task.metadata if isinstance(task.metadata, Mapping) else {}
            inputs = metadata.get("skill_inputs")
            inputs = inputs if isinstance(inputs, Mapping) else {}
            raw_version = metadata.get("skill_version")
            try:
                version = int(raw_version) if raw_version not in (None, "") else None
            except (TypeError, ValueError):
                version = None
            environment = str(metadata.get("skill_environment") or "")
            # A task that was parked for approval must RESUME the skill run that
            # stopped at the checkpoint. Starting a fresh execution would replay
            # the steps that already ran, which is exactly the duplicate side
            # effect a checkpoint exists to prevent.
            resumable = ""
            if task.approved:
                candidates = [
                    row
                    for row in self.skill_service.executions.values()
                    if row.skill_id == skill_id
                    and row.goal == task.instruction
                    and row.status != "completed"
                    and (version is None or row.version == version)
                ]
                if candidates:
                    resumable = max(
                        candidates, key=lambda row: row.started_at
                    ).id
            if resumable:
                result = await self.skill_service.resume(
                    resumable, approved=True
                )
            else:
                result = await self.skill_service.execute(
                    skill_id,
                    inputs=inputs,
                    goal=task.instruction,
                    approved=task.approved,
                    version=version,
                    environment=environment,
                )
            status = str(result.get("status", ""))
            if status == "waiting_approval":
                return TaskOutcome(
                    verified=False,
                    needs_approval=True,
                    detail=str(result.get("reason") or "the skill needs approval")[:300],
                )
            verified = status == "completed" and bool(result.get("verified"))
            evidence = tuple(
                str(row.get("detail") or row.get("instruction") or "")[:200]
                for row in (result.get("results") or ())
                if isinstance(row, Mapping) and row.get("verified")
            )
            return TaskOutcome(
                verified=verified,
                detail=str(
                    result.get("reason")
                    or ("skill execution verified" if verified else status)
                )[:300],
                evidence=evidence[:5],
                steps=tuple(task.steps) if verified else (),
                error=(
                    ""
                    if verified
                    else str(
                        result.get("reason")
                        or result.get("error")
                        or f"skill execution reported {status or 'no status'}"
                    )[:300]
                ),
            )
        if agent in ("research", "researcher", "research-agent"):
            report = await self.research_task(task.instruction)
            sources = tuple(str(item) for item in (report.get("sources") or ()))
            overview = str(report.get("overview") or report.get("summary") or "")
            verified = bool(sources) and bool(overview)
            return TaskOutcome(
                verified=verified,
                detail=overview[:300] or "research completed without a report",
                evidence=sources[:5],
                steps=tuple(task.steps) if verified else (),
                error=(
                    ""
                    if verified
                    else "the research report carried no sourced evidence"
                ),
            )
        if agent in ("developer", "coding", "developer-agent", "coding-agent"):
            result = await self.developer_task(task.instruction, authorize=False)
            status = str(result.get("status", ""))
            if status in ("denied", "refused", "blocked", "waiting_for_approval"):
                return TaskOutcome(
                    verified=False,
                    needs_approval=True,
                    detail=str(
                        result.get("summary") or result.get("reason") or status
                    )[:300],
                )
            verified = status in ("completed", "passed", "success", "verified")
            detail = str(result.get("summary") or status)[:300]
            return TaskOutcome(
                verified=verified,
                detail=detail,
                evidence=(detail,) if verified and detail else (),
                steps=tuple(task.steps) if verified else (),
                error=(
                    ""
                    if verified
                    else f"the developer pipeline reported {status or 'no status'}"
                ),
            )
        return None

    async def _reassess_operation_task(
        self, task: OperationTask
    ) -> tuple[bool, str]:
        """Re-check conditions before a resumed task executes anything.

        This is a STATE re-assessment, not a replay: the objective must still be
        active, the task must still be runnable, its dependencies must still be
        complete, and any path the task declared as a precondition must still
        exist. Work that depended on a live window or a remote page re-checks it
        in its own plan; this hook refuses to start anything on the assumption
        that yesterday's conditions still hold.
        """
        try:
            objective = self.operations.manager.get(task.objective_id)
        except KeyError:
            return False, "the objective no longer exists"
        if objective.status.value != "active":
            return False, f"the objective is {objective.status.value}"
        try:
            current = objective.task(task.id)
        except KeyError:
            return False, "the task is no longer part of the objective"
        if current.state.value not in ("ready", "running"):
            return False, f"the task is {current.state.value}"
        for dependency in current.depends_on:
            try:
                state = objective.task(dependency).state.value
            except KeyError:
                return False, "a dependency is no longer part of the objective"
            if state != "completed":
                return False, f"dependency {dependency} is {state}"
        required_path = str(current.metadata.get("requires_path", "")).strip()
        if required_path and not Path(required_path).expanduser().exists():
            return False, f"the required path no longer exists: {required_path}"
        return True, "state, dependencies and declared preconditions still hold"

    @staticmethod
    def _operation_deadline(value: Any) -> datetime | None:
        if value in (None, ""):
            return None
        if isinstance(value, datetime):
            return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        parsed = datetime.fromisoformat(str(value))
        return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)

    def operations_status(self) -> dict[str, Any]:
        ticker = self._operations_ticker
        return {
            **self.operations.status(),
            "ticks": max(self.operations.ticks, self._operations_ticks),
            "ticker_running": bool(ticker is not None and not ticker.done()),
            "tick_seconds": max(5.0, float(self.config.automation.tick_seconds)),
        }

    def operations_objectives(self) -> list[dict[str, Any]]:
        return [objective.to_dict() for objective in self.operations.manager.objectives()]

    def create_objective(
        self,
        title: str,
        outcome: str,
        *,
        kind: str = "personal",
        autonomy: str = "approval",
        priority: int = 50,
        deadline: Any = None,
        completion_criteria: Any = (),
        tags: Any = (),
        owner: str = "operator",
    ) -> dict[str, Any]:
        objective = self.operations.create_objective(
            title,
            outcome,
            kind=ObjectiveKind(str(kind)),
            autonomy=AutonomyLevel(str(autonomy)),
            priority=int(priority),
            deadline=self._operation_deadline(deadline),
            completion_criteria=tuple(completion_criteria or ()),
            tags=tuple(tags or ()),
            owner=owner,
        )
        self.persist()
        return objective.to_dict()

    def update_objective(self, objective_id: str, **changes: Any) -> dict[str, Any]:
        if "deadline" in changes:
            changes["deadline"] = self._operation_deadline(changes["deadline"])
        objective = self.operations.update_objective(objective_id, **changes)
        self.persist()
        return objective.to_dict()

    def delete_objective(self, objective_id: str) -> dict[str, Any]:
        objective = self.operations.delete_objective(objective_id)
        self.persist()
        return {"status": "deleted", "objective_id": objective.id}

    def control_objective(
        self,
        objective_id: str,
        action: str,
        *,
        reason: str = "",
        priority: int | None = None,
        deadline: Any = None,
        autonomy: str = "",
    ) -> dict[str, Any]:
        """Pause, resume, cancel, prioritize, re-deadline or re-level one objective."""
        if action == "pause":
            objective = self.operations.pause_objective(objective_id, reason=reason)
        elif action == "resume":
            result = self.operations.resume_objective(objective_id)
            self.persist()
            return result
        elif action == "cancel":
            objective = self.operations.cancel_objective(objective_id, reason=reason)
        elif action == "prioritize":
            if priority is None:
                raise ValueError("prioritize needs a priority from 0 to 100.")
            objective = self.operations.update_objective(
                objective_id, priority=int(priority)
            )
        elif action == "deadline":
            objective = self.operations.update_objective(
                objective_id, deadline=self._operation_deadline(deadline)
            )
        elif action == "autonomy":
            if not autonomy:
                raise ValueError("autonomy needs a level.")
            objective = self.operations.update_objective(
                objective_id, autonomy=AutonomyLevel(str(autonomy))
            )
        else:
            raise ValueError(f"Unknown objective action: {action}")
        self.persist()
        return objective.to_dict()

    def add_objective_task(
        self,
        objective_id: str,
        title: str,
        instruction: str,
        *,
        kind: str = "request",
        priority: int = 50,
        due_at: Any = None,
        scheduled_for: Any = None,
        depends_on: Any = (),
        steps: Any = (),
        sensitive: bool = False,
        approval_scope: str = "",
        agent: str = "",
        recurrence: str = "",
        metadata: Any = None,
    ) -> dict[str, Any]:
        schedule = parse_schedule(recurrence) if recurrence else None
        if recurrence and schedule is None:
            raise ValueError(
                'The recurrence states no readable schedule: say when it repeats '
                '("every Monday at 9", "every 2 hours").'
            )
        _, task = self.operations.add_task(
            objective_id,
            title,
            instruction,
            kind=TaskKind(str(kind)),
            priority=int(priority),
            due_at=self._operation_deadline(due_at),
            scheduled_for=self._operation_deadline(scheduled_for),
            depends_on=tuple(depends_on or ()),
            steps=tuple(steps or ()),
            sensitive=bool(sensitive),
            approval_scope=approval_scope,
            agent=agent,
            recurrence=schedule,
            metadata=metadata if isinstance(metadata, Mapping) else {},
        )
        self.persist()
        return task.to_dict()

    def add_objective_milestone(
        self,
        objective_id: str,
        title: str,
        *,
        task_ids: Any = (),
        due_at: Any = None,
    ) -> dict[str, Any]:
        _, milestone = self.operations.add_milestone(
            objective_id,
            title,
            task_ids=tuple(task_ids or ()),
            due_at=self._operation_deadline(due_at),
        )
        self.persist()
        return milestone.to_dict()

    async def run_objective(self, objective_id: str) -> dict[str, Any]:
        result = await self.operations.run_objective(objective_id)
        self.persist()
        return result

    # ── Phase 31: skill library surface ──────────────────────────────────

    def skills_status(self) -> dict[str, Any]:
        """The library's evidence-derived state, not a promise about quality."""
        return self.skill_service.status()

    def skills_catalog(self) -> dict[str, Any]:
        """Every stored version, plus the evidence that put it there."""
        rows = []
        for skill in self.skill_service.catalog.all():
            versions = self.skill_service.catalog.versions(skill.id)
            rows.append(
                {
                    **skill.to_dict(),
                    "versions": [
                        {
                            "version": item.version,
                            "lifecycle": item.lifecycle.value,
                            "parent_version": item.parent_version,
                        }
                        for item in versions
                    ],
                }
            )
        return {
            "status": self.skill_service.status(),
            "skills": rows,
            "evidence": [
                row.to_dict()
                for row in self.skill_service.evidence[-100:]
            ],
            "adaptation_failures": [
                dict(row) for row in self.skill_service.adaptation_failures[-50:]
            ],
        }

    def skill_detail(
        self, skill_id: str, version: int | None = None
    ) -> dict[str, Any]:
        skill = self.skill_service.catalog.get(skill_id, version)
        return {
            "skill": skill.to_dict(),
            "versions": [
                item.to_dict()
                for item in self.skill_service.catalog.versions(skill_id)
            ],
            "executions": [
                row.to_dict()
                for row in self.skill_service.executions.values()
                if row.skill_id == skill_id
            ][-20:],
        }

    def retrieve_skills(
        self,
        goal: str,
        *,
        environment: str = "",
        inputs: Mapping[str, Any] | None = None,
        limit: int = 8,
        include_incompatible: bool = False,
    ) -> dict[str, Any]:
        hits = self.skill_service.retrieve(
            goal,
            environment=environment,
            inputs=inputs,
            limit=limit,
            include_incompatible=include_incompatible,
        )
        return {
            "goal": goal,
            "matches": [hit.to_dict() for hit in hits],
            "count": len(hits),
        }

    async def retrieve_skills_with_context(
        self,
        goal: str,
        *,
        environment: str = "",
        inputs: Mapping[str, Any] | None = None,
        limit: int = 8,
        include_incompatible: bool = False,
    ) -> dict[str, Any]:
        """Phase 31 retrieval with Phase 32 context kept alongside the matches.

        Skill definitions and personal knowledge remain distinct entities: the
        context is returned as evidence for the caller, never merged into a
        stored skill or used to grant a tool the skill did not declare.
        """
        result = self.retrieve_skills(
            goal,
            environment=environment,
            inputs=inputs,
            limit=limit,
            include_incompatible=include_incompatible,
        )
        context = await self.personal_memory.context_for(
            goal, access=self._personal_access(), budget_tokens=220
        )
        result["personal_context"] = context.text
        result["personal_context_tokens"] = context.tokens
        result["personal_context_hits"] = [
            hit.to_dict() for hit in context.hits
        ]
        return result

    def _skill_observations(
        self, goal: str, rows: Any
    ) -> list[SkillObservation]:
        parsed: list[SkillObservation] = []
        for item in rows or ():
            if isinstance(item, SkillObservation):
                parsed.append(item)
                continue
            if not isinstance(item, Mapping):
                continue
            steps = tuple(
                step
                for step in (
                    SkillStep.from_dict(row)
                    for row in (item.get("steps") or ())
                )
                if step is not None
            )
            if not steps:
                continue
            parsed.append(
                SkillObservation(
                    goal=str(item.get("goal") or goal),
                    steps=steps,
                    verified=bool(item.get("verified", False)),
                    environment=str(item.get("environment") or ""),
                    inputs=dict(item.get("inputs") or {}),
                    tools=tuple(str(tool) for tool in (item.get("tools") or ())),
                    duration_ms=float(item.get("duration_ms", 0.0) or 0.0),
                    source=str(item.get("source") or "execution"),
                    agent=str(item.get("agent") or ""),
                )
            )
        return parsed

    def acquire_skill(
        self,
        goal: str,
        observations: Any,
        *,
        name: str = "",
        description: str = "",
        category: str = "",
        demonstrated: bool = False,
        requested_by: str = "operator",
        origin_agent: str = "",
    ) -> dict[str, Any]:
        from novacontrol.skills import SkillCategory

        chosen = None
        if category:
            try:
                chosen = SkillCategory(str(category))
            except ValueError as exc:
                raise ValueError(f"Unknown skill category: {category}") from exc
        result = self.skill_service.acquire(
            goal,
            self._skill_observations(goal, observations),
            name=name,
            description=description,
            category=chosen,
            demonstrated=demonstrated,
            requested_by=requested_by,
            origin_agent=origin_agent,
        )
        return result.to_dict()

    def validate_skill(
        self, skill_id: str, version: int | None = None
    ) -> dict[str, Any]:
        return self.skill_service.validate(skill_id, version).to_dict()

    def adapt_skill(
        self,
        skill_id: str,
        *,
        goal: str,
        inputs: Mapping[str, Any] | None = None,
        environment: str = "",
        target_map: Mapping[str, str] | None = None,
        requested_by: str = "operator",
        version: int | None = None,
    ) -> dict[str, Any]:
        return self.skill_service.adapt(
            skill_id,
            goal=goal,
            inputs=inputs,
            environment=environment,
            target_map=target_map,
            requested_by=requested_by,
            version=version,
        ).to_dict()

    def compose_skills(
        self,
        objective: str,
        skill_ids: Any,
        *,
        inputs_by_skill: Mapping[str, Mapping[str, Any]] | None = None,
        environment: str = "",
        versions: Mapping[str, int] | None = None,
    ) -> dict[str, Any]:
        ids = tuple(str(item) for item in (skill_ids or ()))
        if not ids:
            raise ValueError("A composition needs at least one skill id.")
        return self.skill_service.compose(
            objective,
            ids,
            inputs_by_skill=inputs_by_skill,
            environment=environment,
            versions=versions,
        ).to_dict()

    async def execute_skill(
        self,
        skill_id: str,
        *,
        inputs: Mapping[str, Any] | None = None,
        goal: str = "",
        approved: bool = False,
        version: int | None = None,
        environment: str = "",
    ) -> dict[str, Any]:
        return await self.skill_service.execute(
            skill_id,
            inputs=inputs,
            goal=goal,
            approved=approved,
            version=version,
            environment=environment,
        )

    async def execute_composed_skills(
        self,
        objective: str,
        skill_ids: Any,
        *,
        inputs_by_skill: Mapping[str, Mapping[str, Any]] | None = None,
        environment: str = "",
        approved: bool = False,
    ) -> dict[str, Any]:
        """Execute a composed plan through the same SkillService gate."""
        ids = tuple(str(item) for item in (skill_ids or ()))
        if not ids:
            raise ValueError("A composition needs at least one skill id.")
        result = await self.skill_service.compose_and_execute(
            objective,
            ids,
            inputs_by_skill=inputs_by_skill,
            environment=environment,
            approved=approved,
        )
        self.persist()
        return result

    async def resume_skill(
        self, execution_id: str, *, approved: bool = False
    ) -> dict[str, Any]:
        return await self.skill_service.resume(
            execution_id, approved=approved
        )

    def promote_skill(
        self, skill_id: str, version: int | None = None
    ) -> dict[str, Any]:
        promoted = self.skill_service.promote(skill_id, version)
        self.persist()
        return promoted.to_dict()

    def deprecate_skill(
        self, skill_id: str, reason: str = "", version: int | None = None
    ) -> dict[str, Any]:
        return self.skill_service.deprecate(
            skill_id, version, reason=reason
        ).to_dict()

    def rollback_skill(self, skill_id: str, version: int) -> dict[str, Any]:
        return self.skill_service.rollback(skill_id, version).to_dict()

    def decide_operation_task(
        self,
        objective_id: str,
        task_id: str,
        action: str,
        *,
        by: str = "operator",
        reason: str = "",
    ) -> dict[str, Any]:
        task = self.operations.decide_task(
            objective_id, task_id, action=action, by=by, reason=reason
        )
        self.persist()
        return task.to_dict()

    async def run_operations_tick(self) -> dict[str, Any]:
        result = await self.operations.tick()
        self.persist()
        return result

    def operations_notifications(
        self, *, unread_only: bool = False, limit: int = 50
    ) -> dict[str, Any]:
        rows = self.operations.notifications.list(
            unread_only=unread_only, limit=limit
        )
        return {
            "notifications": [row.to_dict() for row in rows],
            "unread": self.operations.notifications.unread_count,
            "preferences": self.operations.notifications.preferences(),
        }

    def acknowledge_operation_notification(self, notification_id: str) -> dict[str, Any]:
        notification = self.operations.notifications.acknowledge(notification_id)
        self.persist()
        return notification.to_dict()

    def acknowledge_all_operation_notifications(self) -> dict[str, Any]:
        changed = self.operations.notifications.acknowledge_all()
        self.persist()
        return {"status": "acknowledged", "changed": changed}

    def clear_operation_notifications(self) -> dict[str, Any]:
        removed = self.operations.notifications.clear()
        self.persist()
        return {"status": "cleared", "removed": removed}

    def configure_operation_notifications(
        self,
        *,
        enabled_kinds: Any = None,
        dedupe_window_seconds: float | None = None,
        muted: bool | None = None,
    ) -> dict[str, Any]:
        preferences = self.operations.notifications.configure(
            enabled_kinds=None if enabled_kinds is None else tuple(enabled_kinds),
            dedupe_window_seconds=dedupe_window_seconds,
            muted=muted,
        )
        self.persist()
        return preferences

    def _start_operations_ticker(self) -> None:
        """Start the Phase 30 background pass. Idempotent, disabled-aware."""
        if self._operations_ticker is not None and not self._operations_ticker.done():
            return
        if not self.operations.enabled or not self.config.automation.enabled:
            return
        self._operations_ticker = asyncio.get_running_loop().create_task(
            self._operations_loop()
        )

    def _stop_operations_ticker(self) -> None:
        ticker = self._operations_ticker
        self._operations_ticker = None
        if ticker is not None and not ticker.done():
            ticker.cancel()

    async def _operations_loop(self) -> None:
        interval = max(5.0, float(self.config.automation.tick_seconds))
        while True:
            await asyncio.sleep(interval)
            await self._operations_tick()

    async def _operations_tick(self) -> dict[str, Any]:
        """One background pass. A failure is recorded, never fatal to the loop."""
        self._operations_ticks += 1
        try:
            return await self.operations.tick()
        except asyncio.CancelledError:
            raise
        except Exception:
            return {}

    # -- audit surfaces --------------------------------------------------------

    def audit_status(self) -> dict[str, Any]:
        return {
            "records": self.audit.count(),
            "redactions_total": self.audit.report()["redactions_total"],
            **self.audit.report(),
        }

    def audit_entries(self, limit: int = 20) -> list[dict[str, Any]]:
        return [record.to_dict() for record in self.audit.tail(limit)]

    def audit_prune(self) -> dict[str, Any]:
        removed = self.audit.prune()
        self._announce_soon(EventType.AUDIT_PRUNED, removed=removed)
        return {"removed": removed, **self.audit.report()}

    def audit_delete(self, record_id: str) -> dict[str, Any]:
        return {"deleted": self.audit.delete(record_id), **self.audit.report()}

    def audit_clear(self) -> dict[str, Any]:
        removed = self.audit.clear()
        self._announce_soon(EventType.AUDIT_PRUNED, removed=removed)
        return {"removed": removed, **self.audit.report()}

    # ── Phase 15: trajectories, evaluation and reward ───────────────────────

    def _build_evaluation_service(self) -> EvaluationService:
        """Build the trajectory/evaluation/reward layer from configuration.

        Every line this layer draws comes from configuration: the recorder's
        switch, the redactor's, the quality filter's thresholds, the evaluator's
        budgets and the reward engine's weights. Nothing here hard-codes a
        weight, so "what counts as good" is an operator decision rather than a
        constant buried in a request path.

        Storage follows the audit trail: JSONL files inside this application's
        data directory, one folder, three files, no second database and no
        server to run. A build with no data directory gets the in-memory stores
        instead, so the layer is usable from a test with no disk at all.
        """
        settings = self.config.evaluation
        preferences = self.settings.settings
        redactor = Redactor(enabled=settings.redact_sensitive)
        evaluation_config = EvaluationConfig.from_mapping(
            {
                "latency_budget_ms": settings.latency_budget_ms,
                "max_tool_calls": settings.max_tool_calls,
                "max_retries": settings.max_retries,
            }
        )
        reward_config = RewardConfig.from_mapping(
            {
                "component_weights": dict(settings.reward_component_weights),
                "penalty_weights": dict(settings.reward_penalty_weights),
                "latency_budget_ms": settings.latency_budget_ms,
                "max_retries": settings.max_retries,
            }
        )
        trajectories, evaluations, rewards, datasets = build_repositories(
            self.data_dir, cap=preferences.evaluation_max_records
        )
        return EvaluationService(
            recorder=TrajectoryRecorder(
                enabled=self._evaluation_recording_enabled(),
                redactor=redactor,
            ),
            trajectories=trajectories,
            evaluations=evaluations,
            rewards=rewards,
            datasets=datasets,
            evaluator=EvaluationEngine(evaluation_config),
            reward_engine=RewardEngine(reward_config),
            quality=DataQualityFilter(
                QualityConfig(enabled=settings.quality_filter), redactor=redactor
            ),
            metrics=MetricsCalculator(ok_threshold=evaluation_config.ok_threshold),
            retention_days=preferences.evaluation_retention_days,
            max_records=preferences.evaluation_max_records,
            evaluate=settings.evaluate,
            compute_rewards=settings.compute_rewards,
        )

    def _evaluation_recording_enabled(self) -> bool:
        """Whether trajectories are captured: the install switch AND the choice."""
        settings = self.config.evaluation
        return bool(
            settings.enabled
            and settings.record_trajectories
            and self.settings.settings.evaluation_enabled
        )

    def apply_evaluation_settings(self) -> dict[str, Any]:
        """Re-apply the recording switch and retention, live.

        Called at boot and whenever the operator changes a setting: turning
        recording OFF writes out whatever is in flight first (the recorder
        flushes rather than dropping it), and retention changes take effect on
        the next prune.
        """
        recording = self.evaluation.set_recording(self._evaluation_recording_enabled())
        preferences = self.settings.settings
        retention = self.evaluation.set_retention(
            days=preferences.evaluation_retention_days,
            max_records=preferences.evaluation_max_records,
        )
        return {"recording": recording, **retention}

    def evaluation_status(self) -> dict[str, Any]:
        """What is recorded, how it is scored, and what could not be."""
        return self.evaluation.status()

    def evaluation_summary(self) -> dict[str, Any]:
        """The evaluation layer's headline figures, with their definitions."""
        return self.evaluation.summary()

    def evaluation_metrics(self) -> dict[str, Any]:
        """Aggregate metrics over everything stored. Read-only, no sampling."""
        return self.evaluation.metrics_snapshot()

    def evaluation_trajectory(self, trajectory_id: str) -> dict[str, Any]:
        """One stored run: its trajectory, its evaluation and its reward."""
        found = self.evaluation.trajectory(trajectory_id)
        if found is None:
            raise KeyError(f"no trajectory {trajectory_id!r}")
        return found

    def evaluation_rewards(
        self,
        limit: int = 20,
        *,
        min_total: float | None = None,
        max_total: float | None = None,
    ) -> dict[str, Any]:
        """Stored rewards, newest first, with their full breakdowns."""
        results = self.evaluation.list_rewards(
            limit=limit, min_total=min_total, max_total=max_total
        )
        return {"rewards": [result.to_dict() for result in results], "count": len(results)}

    # ── Phase 16: supervised fine-tuning (SFT) ─────────────────────────────

    def _build_training_manager(self) -> TrainingManager:
        """Build the SFT subsystem from configuration and the live services.

        Three attachments matter, and none of them is a new architecture: the
        Phase 15 service (what a dataset is BUILT FROM), the live model manager
        (what a base model's size is) and the resource governor (how much
        memory is really free). Storage follows the audit trail and the
        evaluation layer: JSONL files in one folder inside the data directory —
        no second database, no server, and an in-memory store when this build
        has no data directory at all.
        """
        preferences = self.settings.settings
        datasets, runs, checkpoints, models, evaluations = build_training_repositories(
            self.data_dir, cap=preferences.training_max_records
        )
        return TrainingManager(
            datasets=datasets,
            runs=runs,
            checkpoints=checkpoints,
            models=models,
            evaluations=evaluations,
            source=self.evaluation,
            output_root=self.data_dir / "training_output",
            default_config=self._training_default_config(),
            estimator=ResourceEstimator(
                governor=self.governor,
                monitor=getattr(self, "hardware_monitor", None),
                model_size_lookup=getattr(self.model_manager, "model_size_bytes", None),
            ),
            registry=SFTModelRegistry(models, model_manager=self.model_manager),
            max_checkpoints=preferences.training_max_checkpoints,
            publish=self._training_event,
        )

    def _training_default_config(self) -> TrainingConfig:
        """What a new run inherits, from the config section and the settings.

        The section's policy is read first and the operator's ``defaults``
        mapping over it, then the whole thing goes through the training
        package's OWN validator — there is one validator, not two. ``dry_run``
        is the OR of the two switches, which is the direction a safety switch
        should fail in: turning dry-run on anywhere keeps this machine from
        training, and a real run needs BOTH to say so.
        """
        settings = self.config.training
        preferences = self.settings.settings
        mapping = dict(settings.base_config())
        mapping["dry_run"] = bool(settings.dry_run or preferences.training_dry_run)
        mapping["max_checkpoints"] = preferences.training_max_checkpoints
        return TrainingConfig.from_mapping(mapping)

    def _training_event(self, type_: str, payload: Mapping[str, Any]) -> None:
        """Publish a training event from the manager's synchronous seams."""
        self._announce_soon(type_, **dict(payload))

    def _training_enabled(self) -> bool:
        """Whether this installation offers SFT at all (install AND operator)."""
        return bool(self.config.training.enabled and self.settings.settings.training_enabled)

    def _training_disabled(self) -> dict[str, Any]:
        return {
            "ok": False,
            "refused": True,
            "reason": (
                "supervised fine-tuning is switched off in this installation "
                "(NOVACONTROL_TRAINING_ENABLED / training_enabled)"
            ),
        }

    def apply_training_settings(self) -> dict[str, Any]:
        """Re-derive the training defaults and retention, live.

        Called at boot and whenever the operator changes a training setting:
        the manager's default configuration and checkpoint cap are re-pointed
        here rather than at the next restart, exactly as Phase 15 re-points the
        trajectory recorder.
        """
        config = self._training_default_config()
        self.training.default_config = config
        self.training.checkpoint_manager.max_checkpoints = max(
            1, int(self.settings.settings.training_max_checkpoints)
        )
        return {
            "enabled": self._training_enabled(),
            "dry_run": config.dry_run,
            "hardware_policy": config.hardware_policy,
            "max_checkpoints": self.training.checkpoint_manager.max_checkpoints,
            "output_root": str(self.training.output_root),
        }

    def training_status(self) -> dict[str, Any]:
        """The subsystem's headline state: datasets, runs, models, machine."""
        return {**self.training.status(), "enabled": self._training_enabled()}

    def training_summary(self) -> dict[str, Any]:
        """The same, plus the newest datasets, runs and models by name."""
        return {**self.training.summary(), "enabled": self._training_enabled()}

    # -- datasets --------------------------------------------------------------

    def training_datasets(
        self, *, dataset_type: str = "", name: str = "", limit: int = 50
    ) -> dict[str, Any]:
        found = self.training.datasets_list(dataset_type=dataset_type, name=name, limit=limit)
        return {"datasets": [item.to_dict() for item in found], "count": len(found)}

    def training_dataset(self, dataset_version_id: str) -> dict[str, Any]:
        dataset = self.training.dataset(dataset_version_id)
        if dataset is None:
            raise KeyError(f"no training dataset {dataset_version_id!r}")
        return dataset.to_dict()

    def create_training_dataset(
        self,
        name: str,
        dataset_type: str,
        *,
        rules: Mapping[str, Any] | None = None,
        split: Mapping[str, Any] | None = None,
        version: str = "",
        description: str = "",
        tags: Sequence[str] = (),
    ) -> dict[str, Any]:
        """Build one immutable dataset version from the recorded trajectories."""
        if not self._training_enabled():
            return self._training_disabled()
        try:
            dataset = self.training.create_dataset(
                name,
                dataset_type,
                rules=SelectionRules.from_mapping(rules) if rules else None,
                split=SplitConfig.from_mapping(split) if split else None,
                version=version,
                description=description,
                tags=tuple(str(tag) for tag in tags),
            )
        except (TypeError, ValueError) as exc:
            return {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
        return {"ok": True, "dataset": dataset.to_dict()}

    def validate_training_dataset(self, dataset_version_id: str) -> dict[str, Any]:
        """Check a stored dataset: ids, splits, leakage and statistics."""
        return self.training.validate_dataset(dataset_version_id)

    # -- runs ------------------------------------------------------------------

    def training_runs(
        self,
        *,
        status: str = "",
        model: str = "",
        dataset_version: str = "",
        limit: int = 50,
    ) -> dict[str, Any]:
        found = self.training.runs_list(
            status=status, model=model, dataset_version=dataset_version, limit=limit
        )
        return {"runs": [item.to_dict() for item in found], "count": len(found)}

    def training_run(self, run_id: str) -> dict[str, Any]:
        run = self.training.run(run_id)
        if run is None:
            raise KeyError(f"no training run {run_id!r}")
        return run.to_dict()

    def create_training_run(
        self,
        model: str,
        dataset_version: str,
        *,
        config: Mapping[str, Any] | None = None,
        name: str = "",
    ) -> dict[str, Any]:
        """Validate a configuration, estimate it, and store a CREATED run."""
        if not self._training_enabled():
            return self._training_disabled()
        try:
            run = self.training.create_run(
                model, dataset_version, config=config, name=name
            )
        except (TypeError, ValueError) as exc:
            return {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
        return {"ok": True, "run": run.to_dict()}

    def estimate_training(self, config: Mapping[str, Any]) -> dict[str, Any]:
        """Validate an ad-hoc configuration and estimate it — no run created."""
        return self.training.estimate_config(config)

    def estimate_training_run(self, run_id: str) -> dict[str, Any]:
        """Re-estimate a stored run against the machine as it is NOW."""
        return self.training.estimate_run(run_id)

    async def start_training_run(
        self, run_id: str, *, override: bool = False, confirm: bool = False
    ) -> dict[str, Any]:
        """Validate, estimate and run — off the event loop, never blocking it.

        A dry run is quick, but a real one is minutes to hours: it runs in a
        worker thread (`asyncio.to_thread`) so the API keeps answering while it
        trains, and pause/cancel stay reachable. An UNSAFE estimate is refused
        unless the DEPLOYMENT allows an override AND the caller asked for one;
        a real (non-dry-run) configuration additionally needs confirmation.
        """
        if not self._training_enabled():
            return self._training_disabled()
        if override and not self.config.training.allow_unsafe:
            return {
                "ok": False,
                "refused": True,
                "run_id": run_id,
                "reason": (
                    "overriding an unsafe resource estimate is not allowed in this "
                    "installation (NOVACONTROL_TRAINING_ALLOW_UNSAFE)"
                ),
            }
        return await asyncio.to_thread(
            self.training.start, run_id, override=override, confirm=confirm
        )

    async def resume_training_run(
        self, run_id: str, *, checkpoint_id: str = ""
    ) -> dict[str, Any]:
        """Continue a paused/failed/cancelled run from a loadable checkpoint."""
        if not self._training_enabled():
            return self._training_disabled()
        return await asyncio.to_thread(
            self.training.resume, run_id, checkpoint_id=checkpoint_id
        )

    def pause_training_run(self, run_id: str) -> dict[str, Any]:
        """Ask a running run to stop at its next step (it stays resumable)."""
        return self.training.pause(run_id)

    def cancel_training_run(self, run_id: str) -> dict[str, Any]:
        """End a run: a live one at its next step, a stored one immediately."""
        return self.training.cancel(run_id)

    def training_checkpoints(self, run_id: str) -> dict[str, Any]:
        """Every checkpoint row of one run, with loadability and size."""
        found = self.training.checkpoints(run_id)
        return {"checkpoints": list(found), "count": len(found)}

    async def evaluate_training_run(
        self,
        run_id: str,
        *,
        base: Any = None,
        candidate: Any = None,
        split: str = "test",
        tolerance: float | None = None,
    ) -> dict[str, Any]:
        """Compare the base model against the candidate on the held-out split.

        Without two predictors there is nothing honest to measure: the run is
        recorded as unevaluated instead of being approved on its loss curve.
        Measuring means running models, so it happens off the event loop.
        """
        if not self._training_enabled():
            return self._training_disabled()
        return await asyncio.to_thread(
            self.training.evaluate_run,
            run_id,
            base=base,
            candidate=candidate,
            split=split,
            tolerance=tolerance,
        )

    def training_evaluations(self, *, limit: int = 50) -> dict[str, Any]:
        found = self.training.evaluations_list(limit=limit)
        return {"evaluations": [item.to_dict() for item in found], "count": len(found)}

    # -- the model registry ----------------------------------------------------

    def training_models(
        self, *, status: str = "", base_model: str = "", limit: int = 50
    ) -> dict[str, Any]:
        found = self.training.models_list(status=status, base_model=base_model, limit=limit)
        return {"models": [item.to_dict() for item in found], "count": len(found)}

    def training_model(self, model_id: str) -> dict[str, Any]:
        model = self.training.model(model_id)
        if model is None:
            raise KeyError(f"no trained model {model_id!r}")
        return model.to_dict()

    def training_model_report(self) -> dict[str, Any]:
        """What the registry holds, by status, and which model is in production."""
        return self.training.registry.summary()

    def approve_training_model(
        self, model_id: str, *, approved_by: str = "", note: str = ""
    ) -> dict[str, Any]:
        """Approve from recorded evidence only — never from training loss."""
        return self.training.approve_model(model_id, approved_by=approved_by, note=note)

    def promote_training_model(self, model_id: str, *, note: str = "") -> dict[str, Any]:
        """Make an APPROVED model the production one; explicit, never automatic."""
        return self.training.promote_model(model_id, note=note)

    def reject_training_model(self, model_id: str, *, reason: str = "") -> dict[str, Any]:
        return self.training.reject_model(model_id, reason=reason)

    def deprecate_training_model(self, model_id: str, *, reason: str = "") -> dict[str, Any]:
        return self.training.deprecate_model(model_id, reason=reason)

    def rollback_training_model(self, model_id: str, *, reason: str = "") -> dict[str, Any]:
        """Return production to the model this one replaced."""
        return self.training.rollback_model(model_id, reason=reason)

    # ── Phase 17: preference optimization (DPO / ORPO) ─────────────────────

    def _build_preference_manager(self) -> PreferenceManager:
        """Build the DPO/ORPO subsystem ON the Phase 16 stores and registry.

        The run store, the checkpoint records, the model registry and the
        evaluation records are the training manager's — one registry, one run
        history, one place a model can be promoted from. What is new is a pair
        dataset store and a review queue, both JSONL files in the same folder,
        plus the Phase 15 service every pair is built from.
        """
        preferences = self.settings.settings
        datasets, reviews = build_preference_repositories(
            self.data_dir, cap=preferences.preference_max_records
        )
        return PreferenceManager(
            datasets=datasets,
            reviews=reviews,
            runs=self.training.runs,
            checkpoints=self.training.checkpoints_repo,
            models=self.training.models,
            evaluations=self.training.evaluations,
            supervised_datasets=self.training.datasets,
            source=self.evaluation,
            output_root=self.data_dir / "preference_output",
            default_config=self._preference_default_config(),
            estimator=ResourceEstimator(
                governor=self.governor,
                monitor=getattr(self, "hardware_monitor", None),
                model_size_lookup=getattr(self.model_manager, "model_size_bytes", None),
            ),
            registry=self.training.registry,
            max_checkpoints=preferences.preference_max_checkpoints,
            publish=self._preference_event,
        )

    def _preference_default_config(self) -> PreferenceTrainingConfig:
        """What a new preference run inherits, from the section and the settings.

        ``dry_run`` is the OR of the two switches, the direction a safety switch
        fails in: turning dry-run on anywhere keeps this machine from training,
        and a real run needs BOTH to say otherwise.
        """
        settings = self.config.preference
        preferences = self.settings.settings
        mapping = dict(settings.base_config())
        mapping["dry_run"] = bool(settings.dry_run or preferences.preference_dry_run)
        mapping["max_checkpoints"] = preferences.preference_max_checkpoints
        return PreferenceTrainingConfig.from_mapping(mapping)

    def _preference_event(self, type_: str, payload: Mapping[str, Any]) -> None:
        """Publish a preference event from the manager's synchronous seams."""
        self._announce_soon(type_, **dict(payload))

    def _preference_enabled(self) -> bool:
        """Whether this installation offers DPO/ORPO at all (install AND operator)."""
        return bool(
            self.config.preference.enabled and self.settings.settings.preference_enabled
        )

    def _preference_disabled(self) -> dict[str, Any]:
        return {
            "ok": False,
            "refused": True,
            "reason": (
                "preference optimization is switched off in this installation "
                "(NOVACONTROL_PREFERENCE_ENABLED / preference_enabled)"
            ),
        }

    def apply_preference_settings(self) -> dict[str, Any]:
        """Re-derive the preference defaults and retention, live."""
        config = self._preference_default_config()
        self.preference.preference_defaults = config
        self.preference.default_config = config.as_training_config()
        self.preference.checkpoint_manager.max_checkpoints = max(
            1, int(self.settings.settings.preference_max_checkpoints)
        )
        return {
            "enabled": self._preference_enabled(),
            "dry_run": config.dry_run,
            "algorithm": config.algorithm,
            "beta": config.beta,
            "hardware_policy": config.hardware_policy,
            "max_checkpoints": self.preference.checkpoint_manager.max_checkpoints,
            "output_root": str(self.preference.output_root),
        }

    def preference_status(self) -> dict[str, Any]:
        """The subsystem's headline state: datasets, runs, reviews, algorithms."""
        return {**self.preference.status(), "enabled": self._preference_enabled()}

    def preference_summary(self) -> dict[str, Any]:
        """The same, plus the newest datasets and runs by name."""
        return {**self.preference.summary(), "enabled": self._preference_enabled()}

    def preference_algorithms(self) -> dict[str, Any]:
        """The two objectives, what each costs, and what this machine can do."""
        return self.preference.algorithms()

    # -- preference datasets ---------------------------------------------------

    def preference_datasets(
        self, *, dataset_type: str = "", name: str = "", limit: int = 50
    ) -> dict[str, Any]:
        found = self.preference.preference_datasets(
            dataset_type=dataset_type, name=name, limit=limit
        )
        return {"datasets": [item.to_dict() for item in found], "count": len(found)}

    def preference_dataset(self, dataset_version_id: str) -> dict[str, Any]:
        dataset = self.preference.pair_dataset(dataset_version_id)
        if dataset is None:
            raise KeyError(f"no preference dataset {dataset_version_id!r}")
        return dataset.to_dict()

    def create_preference_dataset(
        self,
        name: str,
        dataset_type: str,
        *,
        rules: Mapping[str, Any] | None = None,
        quality: Mapping[str, Any] | None = None,
        split: Mapping[str, Any] | None = None,
        version: str = "",
        description: str = "",
        tags: Sequence[str] = (),
        queue_for_review: bool = True,
    ) -> dict[str, Any]:
        """Build one immutable preference dataset version from what was recorded."""
        if not self._preference_enabled():
            return self._preference_disabled()
        try:
            dataset = self.preference.build_dataset(
                name,
                dataset_type,
                rules=PreferenceRules.from_mapping(rules) if rules else None,
                quality=PreferenceQualityConfig.from_mapping(quality) if quality else None,
                split=SplitConfig.from_mapping(split) if split else None,
                version=version,
                description=description,
                tags=tuple(str(tag) for tag in tags),
                queue_for_review=queue_for_review,
            )
        except (TypeError, ValueError) as exc:
            return {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
        return {"ok": True, "dataset": dataset.to_dict()}

    def validate_preference_dataset(self, dataset_version_id: str) -> dict[str, Any]:
        """Check a stored pair dataset: pairs, splits, leakage and provenance."""
        return self.preference.validate_dataset(dataset_version_id)

    def preference_pair(self, dataset_version_id: str, preference_id: str) -> dict[str, Any]:
        """One pair inside a version: its candidates, evidence and provenance."""
        return self.preference.inspect_pair(dataset_version_id, preference_id)

    # -- human review ----------------------------------------------------------

    def preference_reviews(
        self, *, pending_only: bool = True, limit: int = 50, dataset_version: str = ""
    ) -> dict[str, Any]:
        """The queue a person works through, with both candidates side by side."""
        found = self.preference.reviews_list(
            pending_only=pending_only, limit=limit, dataset_version=dataset_version
        )
        return {
            "reviews": list(found),
            "count": len(found),
            "stats": self.preference.review_stats(),
        }

    def preference_review(self, preference_id: str) -> dict[str, Any]:
        item = self.preference.review(preference_id)
        if item is None:
            raise KeyError(f"no queued preference pair {preference_id!r}")
        return item

    def submit_preference_pair(
        self,
        *,
        dataset_type: str,
        prompt: Mapping[str, Any],
        chosen: Mapping[str, Any],
        rejected: Mapping[str, Any],
        context: Mapping[str, Any] | None = None,
        chosen_outcome: Mapping[str, Any] | None = None,
        rejected_outcome: Mapping[str, Any] | None = None,
        reviewer: str = "",
        reason: str = "",
        confidence: float = 1.0,
        group_key: str = "",
        tags: Sequence[str] = (),
        enqueue: bool = False,
    ) -> dict[str, Any]:
        """Record a preference a person is asserting (the strongest source there is)."""
        if not self._preference_enabled():
            return self._preference_disabled()
        return self.preference.submit_pair(
            dataset_type=dataset_type,
            prompt=prompt,
            chosen=chosen,
            rejected=rejected,
            context=context,
            chosen_outcome=chosen_outcome,
            rejected_outcome=rejected_outcome,
            reviewer=reviewer,
            reason=reason,
            confidence=confidence,
            group_key=group_key,
            tags=tuple(str(tag) for tag in tags),
            enqueue=enqueue,
        )

    def decide_preference_review(
        self,
        preference_id: str,
        decision: str,
        *,
        reviewer: str = "",
        reason: str = "",
    ) -> dict[str, Any]:
        """Settle a queued pair: choose A, choose B, mark a tie, or reject it."""
        if not self._preference_enabled():
            return self._preference_disabled()
        return self.preference.decide_review(
            preference_id, decision, reviewer=reviewer, reason=reason
        )

    # -- preference runs -------------------------------------------------------

    def preference_runs(
        self, *, algorithm: str = "", status: str = "", limit: int = 50
    ) -> dict[str, Any]:
        """The preference runs, filtered by objective when asked."""
        found = self.preference.preference_runs(
            algorithm=algorithm, status=status, limit=limit
        )
        return {"runs": [item.to_dict() for item in found], "count": len(found)}

    def preference_run(self, run_id: str) -> dict[str, Any]:
        run = self.preference.run(run_id)
        if run is None:
            raise KeyError(f"no preference run {run_id!r}")
        return run.to_dict()

    def create_preference_run(
        self,
        model: str,
        dataset_version: str,
        *,
        config: Mapping[str, Any] | None = None,
        name: str = "",
    ) -> dict[str, Any]:
        """Validate a preference configuration, price it, and store a CREATED run."""
        if not self._preference_enabled():
            return self._preference_disabled()
        try:
            run = self.preference.create_run(
                model, dataset_version, config=config, name=name
            )
        except (TypeError, ValueError) as exc:
            return {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
        return {"ok": True, "run": run.to_dict()}

    def estimate_preference(self, config: Mapping[str, Any]) -> dict[str, Any]:
        """Validate an ad-hoc preference configuration and price it — no run."""
        return self.preference.estimate_config(config)

    def estimate_preference_run(self, run_id: str) -> dict[str, Any]:
        """Re-price a stored preference run against the machine as it is NOW."""
        return self.preference.estimate_run(run_id)

    def dry_run_preference(
        self,
        model: str = "",
        dataset_version: str = "",
        *,
        config: Mapping[str, Any] | None = None,
        algorithm: str = "",
    ) -> dict[str, Any]:
        """Validate and price a DPO or ORPO run — and start nothing."""
        if not self._preference_enabled():
            return self._preference_disabled()
        return self.preference.dry_run(
            model, dataset_version, config=config, algorithm=algorithm
        )

    async def start_preference_run(
        self, run_id: str, *, override: bool = False, confirm: bool = False
    ) -> dict[str, Any]:
        """Validate, estimate and run — off the event loop, never blocking it.

        The rails are Phase 16's, inherited rather than restated: an UNSAFE
        estimate is refused unless this deployment allows an override AND the
        caller asked for one, and a real (non-dry-run) configuration needs an
        explicit confirmation as well.
        """
        if not self._preference_enabled():
            return self._preference_disabled()
        if override and not self.config.preference.allow_unsafe:
            return {
                "ok": False,
                "refused": True,
                "run_id": run_id,
                "reason": (
                    "overriding an unsafe resource estimate is not allowed in this "
                    "installation (NOVACONTROL_PREFERENCE_ALLOW_UNSAFE)"
                ),
            }
        return await asyncio.to_thread(
            self.preference.start, run_id, override=override, confirm=confirm
        )

    async def resume_preference_run(
        self, run_id: str, *, checkpoint_id: str = ""
    ) -> dict[str, Any]:
        """Continue a paused/failed/cancelled preference run from a checkpoint."""
        if not self._preference_enabled():
            return self._preference_disabled()
        return await asyncio.to_thread(
            self.preference.resume, run_id, checkpoint_id=checkpoint_id
        )

    def pause_preference_run(self, run_id: str) -> dict[str, Any]:
        """Ask a running preference run to stop at its next step."""
        return self.preference.pause(run_id)

    def cancel_preference_run(self, run_id: str) -> dict[str, Any]:
        """End a preference run: a live one at its next step, a stored one now."""
        return self.preference.cancel(run_id)

    def preference_checkpoints(self, run_id: str) -> dict[str, Any]:
        """Every checkpoint row of one preference run, with loadability and size."""
        found = self.preference.checkpoints(run_id)
        return {"checkpoints": list(found), "count": len(found)}

    # -- evaluation and the registry -------------------------------------------

    async def evaluate_preference_run(
        self,
        run_id: str,
        *,
        base: Any = None,
        candidate: Any = None,
        sft: Any = None,
        split: str = "test",
        tolerance: float | None = None,
    ) -> dict[str, Any]:
        """Base vs SFT vs preference-optimized on the same held-out pairs.

        The preference loss is not consulted anywhere in here: a model that got
        better at preferring is not thereby a better model, so approval waits
        for measured behaviour on the pairs it has never seen.
        """
        if not self._preference_enabled():
            return self._preference_disabled()
        return await asyncio.to_thread(
            self.preference.evaluate_run,
            run_id,
            base=base,
            candidate=candidate,
            sft=sft,
            split=split,
            tolerance=tolerance,
        )

    def compare_preference_models(
        self,
        dataset_version: str,
        *,
        base: Any,
        candidate: Any,
        sft: Any = None,
        split: str = "test",
        tolerance: float | None = None,
        algorithm: str = "",
    ) -> dict[str, Any]:
        """Compare three models without a run: the same evaluator, on demand."""
        if not self._preference_enabled():
            return self._preference_disabled()
        return self.preference.compare_models(
            dataset_version,
            base=base,
            candidate=candidate,
            sft=sft,
            split=split,
            tolerance=tolerance,
            algorithm=algorithm,
        )

    def preference_evaluations(self, *, limit: int = 50) -> dict[str, Any]:
        """Every stored comparison, newest first, with its regressions."""
        found = self.preference.evaluations_list(limit=limit)
        return {"evaluations": [item.to_dict() for item in found], "count": len(found)}

    def preference_models(
        self, *, status: str = "", algorithm: str = "", limit: int = 50
    ) -> dict[str, Any]:
        """Registered models, filtered to the preference objectives.

        The registry is Phase 16's — the same records, the same statuses, the
        same explicit approval path — so this is a VIEW, not a second registry.
        """
        wanted = algorithm.strip().lower()
        found = [
            item
            for item in self.training.models_list(status=status, limit=0)
            if item.algorithm in ("dpo", "orpo") and (not wanted or item.algorithm == wanted)
        ]
        if limit and limit > 0:
            found = found[:limit]
        return {"models": [item.to_dict() for item in found], "count": len(found)}

    def preference_model(self, model_id: str) -> dict[str, Any]:
        model = self.training.model(model_id)
        if model is None:
            raise KeyError(f"no trained model {model_id!r}")
        return model.to_dict()

    # ── Phase 18: RLHF / RLAIF ─────────────────────────────────────────────

    def _build_rlhf_manager(self) -> RLHFManager:
        """Build the RLHF/RLAIF subsystem ON the Phase 16 stores and registry.

        The run store, the checkpoint records, the model registry and the
        evaluation records are the training manager's — one registry, one run
        history, one place a model can be promoted from, for the third time.
        Four JSONL files are new: feedback, ratings, reward datasets and
        disagreement records. The evaluation dataset store is Phase 16's,
        because an RL candidate is compared on the SAME held-out examples every
        other model was measured on.
        """
        preferences = self.settings.settings
        repos = build_rlhf_repositories(
            self.data_dir, cap=preferences.rlhf_max_records
        )
        return RLHFManager(
            datasets=repos.datasets,
            feedback=repos.feedback,
            ratings=repos.ratings,
            disagreements=repos.disagreements,
            runs=self.training.runs,
            checkpoints=self.training.checkpoints_repo,
            models=self.training.models,
            evaluations=self.training.evaluations,
            supervised_datasets=self.training.datasets,
            output_root=self.data_dir / "rlhf_output",
            default_config=self._rlhf_default_config(),
            estimator=ResourceEstimator(
                governor=self.governor,
                monitor=getattr(self, "hardware_monitor", None),
                model_size_lookup=getattr(self.model_manager, "model_size_bytes", None),
            ),
            registry=self.training.registry,
            max_checkpoints=preferences.rlhf_max_checkpoints,
            publish=self._rlhf_event,
        )

    def _rlhf_default_config(self) -> RLTrainingConfig:
        """What a new RL run inherits, from the section and the settings.

        ``dry_run`` is the OR of the two switches, the direction a safety switch
        fails in: turning dry-run on anywhere keeps this machine from training,
        and a real run needs BOTH to say otherwise.
        """
        settings = self.config.rlhf
        preferences = self.settings.settings
        mapping = dict(settings.base_config())
        mapping["dry_run"] = bool(settings.dry_run or preferences.rlhf_dry_run)
        mapping["max_checkpoints"] = preferences.rlhf_max_checkpoints
        return RLTrainingConfig.from_mapping(mapping)

    def _rlhf_event(self, type_: str, payload: Mapping[str, Any]) -> None:
        """Publish an RLHF event from the manager's synchronous seams."""
        self._announce_soon(type_, **dict(payload))

    def _rlhf_enabled(self) -> bool:
        """Whether this installation offers RLHF/RLAIF at all (install AND operator)."""
        return bool(self.config.rlhf.enabled and self.settings.settings.rlhf_enabled)

    def _rlhf_disabled(self) -> dict[str, Any]:
        return {
            "ok": False,
            "refused": True,
            "reason": (
                "RLHF/RLAIF is switched off in this installation "
                "(NOVACONTROL_RLHF_ENABLED / rlhf_enabled)"
            ),
        }

    def apply_rlhf_settings(self) -> dict[str, Any]:
        """Re-derive the RL defaults and retention, live."""
        config = self._rlhf_default_config()
        self.rlhf.rl_defaults = config
        self.rlhf.default_config = config.as_training_config()
        self.rlhf.checkpoint_manager.max_checkpoints = max(
            1, int(self.settings.settings.rlhf_max_checkpoints)
        )
        return {
            "enabled": self._rlhf_enabled(),
            "dry_run": config.dry_run,
            "mode": config.mode,
            "algorithm": config.algorithm,
            "reward_provider": config.reward_provider,
            "hardware_policy": config.hardware_policy,
            "max_checkpoints": self.rlhf.checkpoint_manager.max_checkpoints,
            "output_root": str(self.rlhf.output_root),
        }

    def rlhf_status(self) -> dict[str, Any]:
        """The subsystem's headline state: feedback, ratings, datasets, runs."""
        return {**self.rlhf.status(), "enabled": self._rlhf_enabled()}

    def rlhf_summary(self) -> dict[str, Any]:
        """The same, plus the newest datasets and runs by name."""
        return {**self.rlhf.summary(), "enabled": self._rlhf_enabled()}

    def rlhf_algorithms(self) -> dict[str, Any]:
        """The modes and policy optimizers, and what this machine can do."""
        return self.rlhf.algorithms()

    # -- human feedback --------------------------------------------------------

    def submit_rlhf_feedback(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Record one short, structured piece of feedback (never a reasoning trace)."""
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        trajectory = None
        raw = payload.get("trajectory")
        if isinstance(raw, Mapping):
            try:
                trajectory = AgentTrajectory.from_dict(dict(raw))
            except (TypeError, ValueError):
                trajectory = None
        rating = payload.get("rating")
        confidence = payload.get("confidence")
        return self.rlhf.submit_feedback(
            feedback_type=str(payload.get("feedback_type", "accept")),
            trajectory_id=str(
                payload.get("trajectory_id", payload.get("trajectory_id", ""))
            ),
            task_id=str(payload.get("task_id", "")),
            user_ref=str(payload.get("user_ref", "")),
            session_ref=str(payload.get("session_ref", "")),
            rating=float(rating) if isinstance(rating, (int, float)) else None,
            selected_candidate=str(payload.get("selected_candidate", "")),
            correction=str(payload.get("correction", "")),
            reason_category=str(payload.get("reason_category", "")),
            confidence=float(confidence)
            if isinstance(confidence, (int, float))
            else None,
            trajectory=trajectory,
        )

    def rlhf_feedback(
        self,
        *,
        status: str = "",
        feedback_type: str = "",
        trajectory_id: str = "",
        pending_only: bool = False,
        limit: int = 50,
    ) -> dict[str, Any]:
        rows = self.rlhf.feedback_list(
            status=status,
            feedback_type=feedback_type,
            trajectory_id=trajectory_id,
            pending_only=pending_only,
            limit=limit,
        )
        return {
            "feedback": rows,
            "count": len(rows),
            "stats": self.rlhf.feedback_stats(),
        }

    def decide_rlhf_feedback(
        self, feedback_id: str, decision: str, *, reviewer: str = "", reason: str = ""
    ) -> dict[str, Any]:
        """Settle a held feedback row: accepted stays usable, rejected does not."""
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        return self.rlhf.decide_feedback(
            feedback_id, decision, reviewer=reviewer, reason=reason
        )

    # -- AI ratings ------------------------------------------------------------

    def rate_rlhf_subject(
        self,
        subject: Mapping[str, Any],
        *,
        evaluator: str = "auto",
        criteria: Sequence[str] = (),
        save: bool = True,
    ) -> dict[str, Any]:
        """Ask an evaluator for a structured rating of observable facts."""
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        return self.rlhf.rate(
            subject, evaluator=evaluator, criteria=criteria, save=save
        )

    def rlhf_ratings(
        self, *, trajectory_id: str = "", evaluator_id: str = "", limit: int = 50
    ) -> dict[str, Any]:
        rows = self.rlhf.ratings_list(
            trajectory_id=trajectory_id, evaluator_id=evaluator_id, limit=limit
        )
        return {"ratings": rows, "count": len(rows), "stats": self.rlhf.rating_stats()}

    def rlhf_disagreements(
        self, *, detect: bool = False, kind: str = "", limit: int = 50
    ) -> dict[str, Any]:
        """Recorded disagreements, optionally detecting new ones first."""
        if detect:
            self.rlhf.detect_disagreements()
        rows = self.rlhf.disagreements_list(kind=kind, limit=limit)
        return {
            "disagreements": rows,
            "count": len(rows),
            "stats": self.rlhf.disagreement_stats(),
        }

    # -- reward datasets -------------------------------------------------------

    def rlhf_datasets(
        self, *, mode: str = "", name: str = "", limit: int = 50
    ) -> dict[str, Any]:
        found = self.rlhf.reward_datasets_list(mode=mode, name=name, limit=limit)
        return {"datasets": [item.to_dict() for item in found], "count": len(found)}

    def rlhf_dataset(self, dataset_version_id: str) -> dict[str, Any]:
        dataset = self.rlhf.reward_dataset(dataset_version_id)
        if dataset is None:
            raise KeyError(f"no reward dataset {dataset_version_id!r}")
        return dataset.to_dict()

    def create_rlhf_dataset(
        self,
        name: str,
        *,
        mode: str = "",
        rules: Mapping[str, Any] | None = None,
        split: Mapping[str, Any] | None = None,
        version: str = "",
        description: str = "",
        tags: Sequence[str] = (),
        max_examples: int = 0,
        limit: int = 200,
    ) -> dict[str, Any]:
        """Build one immutable reward dataset version from what was recorded.

        The raw material is Phase 15's store — trajectories, their evaluations
        and their rewards — plus the feedback and ratings recorded here. Nothing
        is invented: an installation with nothing recorded builds an empty
        version and validation says so, rather than a dataset made of guesses.
        """
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        merged_rules = dict(rules) if isinstance(rules, Mapping) else {}
        if max_examples > 0:
            merged_rules.setdefault("max_examples", int(max_examples))
        rules_config = (
            RewardDatasetRules.from_mapping(merged_rules) if merged_rules else None
        )
        bounded = max(0, int(limit))
        try:
            dataset = self.rlhf.build_dataset(
                name,
                mode=mode,
                version=version,
                description=description,
                rules=rules_config,
                split=SplitConfig.from_mapping(split) if split else None,
                trajectories=self.evaluation.list_trajectories(limit=bounded),
                evaluations=self.evaluation.list_evaluations(limit=bounded),
                rewards=self.evaluation.list_rewards(limit=bounded),
                tags=tuple(str(tag) for tag in tags),
            )
        except (TypeError, ValueError) as exc:
            return {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
        return {"ok": True, "dataset": dataset.to_dict()}

    def validate_rlhf_dataset(self, dataset_version_id: str) -> dict[str, Any]:
        """Check a stored reward dataset: sources, integrity, splits, leakage.

        A version that does not exist is reported as missing, not as invalid:
        "there is no such dataset" and "this dataset is faulty" are different
        answers, and only the second one is a verdict about the data.
        """
        if self.rlhf.reward_dataset(dataset_version_id) is None:
            raise KeyError(f"no reward dataset version {dataset_version_id!r}")
        return self.rlhf.validate_dataset(dataset_version_id)

    def rlhf_held(self, dataset_version_id: str) -> dict[str, Any]:
        """Rows a dataset held back, so a person can see what was excluded and why.

        A missing version says so instead of answering with an empty list: "this
        dataset held nothing back" and "there is no such dataset" are different
        facts and a reader must not have to guess which one it got.
        """
        if self.rlhf.reward_dataset(dataset_version_id) is None:
            return {
                "ok": False,
                "reason": f"no reward dataset version {dataset_version_id!r}",
                "examples": [],
                "count": 0,
            }
        held = self.rlhf.held_examples(dataset_version_id)
        return {"ok": True, "examples": [item.to_dict() for item in held], "count": len(held)}

    # -- planning, dry run and runs --------------------------------------------

    def estimate_rlhf(self, config: Mapping[str, Any]) -> dict[str, Any]:
        """Validate an ad-hoc RL configuration and price it — no run."""
        return self.rlhf.estimate_config(config)

    def rlhf_pipeline(
        self, config: Mapping[str, Any] | None = None, dataset_version: str = ""
    ) -> dict[str, Any]:
        """The stage-by-stage plan for one configuration and dataset."""
        return self.rlhf.pipeline_plan(config, dataset_version)

    def dry_run_rlhf(
        self,
        model: str = "",
        dataset_version: str = "",
        *,
        config: Mapping[str, Any] | None = None,
        mode: str = "",
        algorithm: str = "",
    ) -> dict[str, Any]:
        """Validate, price, plan and simulate an RL run — and start nothing."""
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        return self.rlhf.dry_run(
            model, dataset_version, config=config, mode=mode, algorithm=algorithm
        )

    def rlhf_runs(
        self, *, mode: str = "", status: str = "", limit: int = 50
    ) -> dict[str, Any]:
        found = self.rlhf.rl_runs(mode=mode, status=status, limit=limit)
        return {"runs": [item.to_dict() for item in found], "count": len(found)}

    def rlhf_run(self, run_id: str) -> dict[str, Any]:
        run = self.rlhf.run(run_id)
        if run is None:
            raise KeyError(f"no RL run {run_id!r}")
        return run.to_dict()

    def create_rlhf_run(
        self,
        model: str,
        dataset_version: str,
        *,
        config: Mapping[str, Any] | None = None,
        name: str = "",
    ) -> dict[str, Any]:
        """Validate an RL configuration, audit its rewards, and store a CREATED run."""
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        try:
            run = self.rlhf.create_run(model, dataset_version, config=config, name=name)
        except (TypeError, ValueError) as exc:
            return {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
        return {"ok": True, "run": run.to_dict()}

    def estimate_rlhf_run(self, run_id: str) -> dict[str, Any]:
        """Re-price a stored RL run against the machine as it is NOW."""
        return self.rlhf.estimate_run(run_id)

    async def start_rlhf_run(
        self, run_id: str, *, override: bool = False, confirm: bool = False
    ) -> dict[str, Any]:
        """Validate, estimate and run — off the event loop, never blocking it.

        The rails are Phase 16's: an UNSAFE estimate is refused unless this
        deployment allows an override AND the caller asked for one, a real
        (non-dry-run) configuration needs an explicit confirmation, and a real
        run also needs a wired policy-optimizer runner — the mock cannot stand
        in for one.
        """
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        if override and not self.config.rlhf.allow_unsafe:
            return {
                "ok": False,
                "refused": True,
                "run_id": run_id,
                "reason": (
                    "overriding an unsafe resource estimate is not allowed in this "
                    "installation (NOVACONTROL_RLHF_ALLOW_UNSAFE)"
                ),
            }
        return await asyncio.to_thread(
            self.rlhf.start, run_id, override=override, confirm=confirm
        )

    async def resume_rlhf_run(
        self, run_id: str, *, checkpoint_id: str = ""
    ) -> dict[str, Any]:
        """Continue a paused/failed/cancelled RL run from a checkpoint."""
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        return await asyncio.to_thread(
            self.rlhf.resume, run_id, checkpoint_id=checkpoint_id
        )

    def pause_rlhf_run(self, run_id: str) -> dict[str, Any]:
        """Ask a running RL run to stop at its next step."""
        return self.rlhf.pause(run_id)

    def cancel_rlhf_run(self, run_id: str) -> dict[str, Any]:
        """End an RL run: a live one at its next step, a stored one now."""
        return self.rlhf.cancel(run_id)

    def rlhf_checkpoints(self, run_id: str) -> dict[str, Any]:
        """Every checkpoint row of one RL run, with loadability and size.

        A run that does not exist is named, for the same reason: an empty list
        would be indistinguishable from a run that has not checkpointed yet.
        """
        if self.rlhf.runs.get(run_id) is None:
            return {
                "ok": False,
                "reason": f"no run {run_id!r}",
                "checkpoints": [],
                "count": 0,
            }
        found = self.rlhf.checkpoints(run_id)
        return {"ok": True, "checkpoints": list(found), "count": len(found)}

    # -- evaluation and the registry -------------------------------------------

    async def evaluate_rlhf_run(
        self,
        run_id: str,
        *,
        base: Any = None,
        candidate: Any = None,
        sft: Any = None,
        preference: Any = None,
        dataset_version: str = "",
        split: str = "test",
        tolerance: float | None = None,
    ) -> dict[str, Any]:
        """Base, SFT and preference models against the RL candidate, measured.

        The run's reward is recorded BESIDE the comparison and never used as its
        verdict: a model that learned to earn a bigger number has not thereby
        been shown to be better at anything.
        """
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        return await asyncio.to_thread(
            self.rlhf.evaluate_run,
            run_id,
            base=base,
            candidate=candidate,
            sft=sft,
            preference=preference,
            dataset_version=dataset_version,
            split=split,
            tolerance=tolerance,
        )

    def compare_rlhf_models(
        self,
        dataset_version: str,
        *,
        base: Any,
        candidate: Any,
        sft: Any = None,
        preference: Any = None,
        split: str = "test",
        tolerance: float | None = None,
        run_id: str = "",
    ) -> dict[str, Any]:
        """Compare up to four models without a run: the same evaluator, on demand."""
        if not self._rlhf_enabled():
            return self._rlhf_disabled()
        return self.rlhf.compare_models(
            dataset_version,
            base=base,
            candidate=candidate,
            sft=sft,
            preference=preference,
            split=split,
            tolerance=tolerance,
            run_id=run_id,
        )

    def rlhf_evaluations(self, *, limit: int = 50) -> dict[str, Any]:
        """Every stored comparison, newest first, with its regressions."""
        found = self.rlhf.rl_evaluations_list(limit=limit)
        return {"evaluations": found, "count": len(found)}

    def rlhf_models(
        self, *, status: str = "", mode: str = "", limit: int = 50
    ) -> dict[str, Any]:
        """Registered models, filtered to the RL modes.

        The registry is Phase 16's — the same records, the same statuses, the
        same explicit approval path — so this is a VIEW, not a second registry.
        """
        wanted = mode.strip().lower()
        found = [
            item
            for item in self.training.models_list(status=status, limit=0)
            if item.algorithm in MODES and (not wanted or item.algorithm == wanted)
        ]
        if limit and limit > 0:
            found = found[:limit]
        return {"models": [item.to_dict() for item in found], "count": len(found)}

    def rlhf_model(self, model_id: str) -> dict[str, Any]:
        model = self.training.model(model_id)
        if model is None:
            raise KeyError(f"no trained model {model_id!r}")
        return model.to_dict()

    # ── Phase 19: RLVR + critique-based learning ────────────────────────────

    def _build_rlvr_manager(self) -> RLVRManager:
        """Build the RLVR subsystem ON the Phase 16/18 stores and the registry.

        The run store, the checkpoint records, the model registry and the
        evaluation records are the training manager's — one run history, one
        place a model can be promoted from, for the fourth time. Three JSONL
        files are new: critiques, corrections and critique dataset versions.
        The verifier registry is this subsystem's own, because a verifier is a
        check, not a model, and its integrity state belongs beside the runs
        that depend on it.
        """
        preferences = self.settings.settings
        repos = build_rlvr_repositories(
            self.data_dir, cap=preferences.rlvr_max_records
        )
        return RLVRManager(
            critiques=repos.critiques,
            corrections=repos.corrections,
            critique_datasets=repos.datasets,
            datasets=self.rlhf.reward_datasets,
            feedback=self.rlhf.feedback,
            ratings=self.rlhf.ratings,
            disagreements=self.rlhf.disagreements,
            runs=self.training.runs,
            checkpoints=self.training.checkpoints_repo,
            models=self.training.models,
            evaluations=self.training.evaluations,
            supervised_datasets=self.training.datasets,
            output_root=self.data_dir / "rlvr_output",
            default_config=self._rlvr_default_config().rl,
            estimator=ResourceEstimator(
                governor=self.governor,
                monitor=getattr(self, "hardware_monitor", None),
                model_size_lookup=getattr(self.model_manager, "model_size_bytes", None),
            ),
            registry=self.training.registry,
            max_checkpoints=preferences.rlvr_max_checkpoints,
            publish=self._rlvr_event,
        )

    def _rlvr_default_config(self) -> RLVRTrainingConfig:
        """What a new RLVR run inherits, from the section and the settings.

        ``dry_run`` is the OR of the two switches, the direction a safety switch
        fails in, and the two flags that make a reward checkable —
        deterministic-only verification and mandatory evidence — come from the
        section, where an operator writes down what may count as proof.
        """
        settings = self.config.rlvr
        preferences = self.settings.settings
        mapping = dict(settings.base_config())
        mapping["dry_run"] = bool(settings.dry_run or preferences.rlvr_dry_run)
        mapping["max_checkpoints"] = preferences.rlvr_max_checkpoints
        rl = RLTrainingConfig.from_mapping(mapping)
        return RLVRTrainingConfig(
            rl=rl,
            verifiers=replace(
                VerifierPolicyConfig(),
                deterministic_only=bool(settings.deterministic_only),
            ),
            reward=replace(
                VerifiableRewardConfig(),
                require_evidence=bool(settings.require_evidence),
            ),
            critique=replace(
                CritiqueConfig(), enabled=bool(settings.critique_enabled)
            ),
        )

    def _rlvr_event(self, type_: str, payload: Mapping[str, Any]) -> None:
        """Publish an RLVR event from the manager's synchronous seams."""
        self._announce_soon(type_, **dict(payload))

    def _rlvr_enabled(self) -> bool:
        """Whether this installation offers RLVR at all (install AND operator)."""
        return bool(self.config.rlvr.enabled and self.settings.settings.rlvr_enabled)

    def _rlvr_disabled(self) -> dict[str, Any]:
        return {
            "ok": False,
            "refused": True,
            "reason": (
                "RLVR is switched off in this installation "
                "(NOVACONTROL_RLVR_ENABLED / rlvr_enabled)"
            ),
        }

    def apply_rlvr_settings(self) -> dict[str, Any]:
        """Re-derive the RLVR defaults and retention, live."""
        config = self._rlvr_default_config()
        self.rlvr.rlvr_defaults = config
        self.rlvr.default_config = config.rl.as_training_config()
        self.rlvr.checkpoint_manager.max_checkpoints = max(
            1, int(self.settings.settings.rlvr_max_checkpoints)
        )
        self.rlvr.method.config = config.critique
        self.rlvr.method.reward_config = config.reward
        self.rlvr.verifiers_registry.policy = config.verifiers
        return {
            "enabled": self._rlvr_enabled(),
            "dry_run": config.dry_run,
            "algorithm": config.algorithm,
            "deterministic_only": config.verifiers.deterministic_only,
            "require_evidence": config.reward.require_evidence,
            "critique_enabled": config.critique.enabled,
            "max_checkpoints": self.rlvr.checkpoint_manager.max_checkpoints,
            "output_root": str(self.rlvr.output_root),
        }

    def rlvr_status(self) -> dict[str, Any]:
        """The subsystem's headline state: verifiers, critiques, datasets, runs."""
        return {**self.rlvr.rlvr_status(), "enabled": self._rlvr_enabled()}

    def rlvr_summary(self) -> dict[str, Any]:
        """The same, plus the newest critiques and datasets by name."""
        return {**self.rlvr.rlvr_summary(), "enabled": self._rlvr_enabled()}

    # -- verifiers -------------------------------------------------------------

    def rlvr_verifiers(self) -> dict[str, Any]:
        """Every registered verifier, with the registry's integrity state."""
        return {"ok": True, **self.rlvr.verifiers()}

    def register_rlvr_verifier(
        self, verifier: RLVRVerifier, *, replace_existing: bool = False
    ) -> dict[str, Any]:
        """Register a verifier (a plugin or a capability registers its checks)."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        return self.rlvr.register_verifier(verifier, replace_existing=replace_existing)

    def register_plugin_verifiers(self) -> dict[str, Any]:
        """Ask every loaded plugin for domain verifiers and register them.

        The Plugin SDK stays the ONE plugin architecture: a plugin exposes
        ``verifiers()`` (Verifier objects) and this method is how they reach the
        registry. Nothing is discovered that the existing plugin manager did not
        load, and a plugin that raises is reported, not trusted.
        """
        found: list[str] = []
        problems: dict[str, str] = {}
        for record in self.plugins.plugins():
            plugin_id = str(getattr(record, "plugin_id", "") or "plugin")
            plugin = (
                getattr(record, "plugin", None)
                or getattr(record, "instance", None)
                or getattr(record, "target", None)
            )
            getter = getattr(plugin, "verifiers", None)
            if not callable(getter):
                continue
            try:
                items = list(getter() or ())
            except Exception as exc:  # noqa: BLE001 - a plugin bug is not ours
                problems[plugin_id] = f"{type(exc).__name__}: {exc}"
                continue
            for item in items:
                if not isinstance(item, RLVRVerifier):
                    problems[plugin_id] = "verifiers() returned a non-verifier"
                    continue
                outcome = self.rlvr.register_verifier(item)
                if outcome.get("ok"):
                    found.append(item.verifier_id)
                else:
                    problems[plugin_id] = str(outcome.get("reason", "registration refused"))
        return {"ok": True, "registered": found, "problems": problems}

    def disable_rlvr_verifier(
        self, verifier_id: str, *, reason: str = ""
    ) -> dict[str, Any]:
        """Stop a verifier from supporting rewards. It cannot be edited into passing."""
        return self.rlvr.disable_verifier(verifier_id, reason=reason)

    def enable_rlvr_verifier(self, verifier_id: str) -> dict[str, Any]:
        return self.rlvr.enable_verifier(verifier_id)

    # -- verification, rewards and critiques ------------------------------------

    def verify_rlvr(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Verify a batch of checkable questions against frozen expectations."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        questions = payload.get("questions")
        rows = [dict(item) for item in questions] if isinstance(questions, (list, tuple)) else []
        config = payload.get("config")
        return self.rlvr.verify(
            rows, config=config if isinstance(config, Mapping) else None
        )

    def rlvr_reward(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """A verifiable reward from verification results, with its integrity audit."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        results = payload.get("verifications")
        rows = [dict(item) for item in results] if isinstance(results, (list, tuple)) else []
        config = payload.get("config")
        return self.rlvr.reward_for(
            rows,
            config=config if isinstance(config, Mapping) else None,
            task_id=str(payload.get("task_id", "") or ""),
            trajectory_id=str(payload.get("trajectory_id", "") or ""),
            correction_verified=bool(payload.get("correction_verified")),
        )

    def record_rlvr_critiques(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Generate structured critiques from recorded evidence and store them."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        results = payload.get("verifications")
        rows = [dict(item) for item in results] if isinstance(results, (list, tuple)) else []
        trajectory = payload.get("trajectory")
        config = payload.get("config")
        return self.rlvr.record_critiques(
            rows,
            trajectory=trajectory if isinstance(trajectory, Mapping) else None,
            config=config if isinstance(config, Mapping) else None,
            store=bool(payload.get("store", True)),
        )

    def rlvr_critiques(
        self,
        *,
        trajectory_id: str = "",
        category: str = "",
        severity: str = "",
        source: str = "",
        limit: int = 50,
    ) -> dict[str, Any]:
        found = self.rlvr.critiques_list(
            trajectory_id=trajectory_id,
            category=category,
            severity=severity,
            source=source,
            limit=limit,
            newest_first=True,
        )
        return {
            "critiques": [item.to_dict() for item in found],
            "count": len(found),
            "stats": self.rlvr.critique_stats(),
        }

    def rlvr_corrections(
        self, *, status: str = "", limit: int = 50, pending_only: bool = False
    ) -> dict[str, Any]:
        found = (
            self.rlvr.corrections_pending(limit=limit)
            if pending_only
            else self.rlvr.corrections_list(status=status, limit=limit, newest_first=True)
        )
        return {
            "corrections": [item.to_dict() for item in found],
            "count": len(found),
            "stats": self.rlvr.correction_stats(),
        }

    def propose_rlvr_corrections(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Propose corrections for stored critiques and record the verdicts."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        critique_ids = payload.get("critique_ids")
        proposals = payload.get("proposals")
        inputs = payload.get("original_inputs")
        outputs = payload.get("original_outputs")
        critiques = payload.get("critiques")
        return self.rlvr.propose_corrections(
            critiques=[dict(item) for item in critiques]
            if isinstance(critiques, (list, tuple))
            else [],
            critique_ids=[str(item) for item in critique_ids]
            if isinstance(critique_ids, (list, tuple))
            else [],
            proposals={
                str(key): dict(value)
                for key, value in proposals.items()
                if isinstance(value, Mapping)
            }
            if isinstance(proposals, Mapping)
            else None,
            original_inputs={
                str(key): dict(value)
                for key, value in inputs.items()
                if isinstance(value, Mapping)
            }
            if isinstance(inputs, Mapping)
            else None,
            original_outputs={
                str(key): dict(value)
                for key, value in outputs.items()
                if isinstance(value, Mapping)
            }
            if isinstance(outputs, Mapping)
            else None,
            config=payload.get("config") if isinstance(payload.get("config"), Mapping) else None,
        )

    # -- critique datasets -------------------------------------------------------

    def create_rlvr_critique_dataset(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Build and store one immutable critique dataset version."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        name = str(payload.get("name", "") or "")
        if not name:
            return {"ok": False, "reason": "a critique dataset needs a name"}
        critique_ids = payload.get("critique_ids")
        correction_ids = payload.get("correction_ids")
        critiques = payload.get("critiques")
        corrections = payload.get("corrections")
        tags = payload.get("tags")
        return self.rlvr.build_critique_dataset(
            name,
            critiques=[dict(item) for item in critiques]
            if isinstance(critiques, (list, tuple))
            else [],
            critique_ids=[str(item) for item in critique_ids]
            if isinstance(critique_ids, (list, tuple))
            else [],
            corrections=[dict(item) for item in corrections]
            if isinstance(corrections, (list, tuple))
            else [],
            correction_ids=[str(item) for item in correction_ids]
            if isinstance(correction_ids, (list, tuple))
            else [],
            version=str(payload.get("version", "") or ""),
            description=str(payload.get("description", "") or ""),
            tags=[str(item) for item in tags] if isinstance(tags, (list, tuple)) else [],
        )

    def rlvr_critique_datasets(self, *, name: str = "", limit: int = 50) -> dict[str, Any]:
        found = self.rlvr.critique_datasets_list(name=name, limit=limit)
        return {
            "datasets": [item.to_dict() for item in found],
            "count": len(found),
        }

    def rlvr_critique_dataset(self, dataset_version_id: str) -> dict[str, Any]:
        payload = self.rlvr.dataset_preview(dataset_version_id)
        if not payload.get("ok"):
            raise KeyError(f"no critique dataset {dataset_version_id!r}")
        return payload

    def validate_rlvr_critique_dataset(self, dataset_version_id: str) -> dict[str, Any]:
        """Whether this dataset can train anything, and what is missing."""
        if self.rlvr.critique_dataset(dataset_version_id) is None:
            raise KeyError(f"no critique dataset {dataset_version_id!r}")
        return self.rlvr.validate_critique_dataset(dataset_version_id)

    def rlvr_held(self, dataset_version_id: str) -> dict[str, Any]:
        """Rows this dataset held back, so a person can settle them."""
        if self.rlvr.critique_dataset(dataset_version_id) is None:
            return {
                "ok": False,
                "reason": f"no critique dataset {dataset_version_id!r}",
                "corrections": [],
                "count": 0,
            }
        found = self.rlvr.held_critique_examples(dataset_version_id)
        return {
            "ok": True,
            "corrections": [item.to_dict() for item in found],
            "count": len(found),
        }

    def rlvr_preference_pairs(
        self, dataset_version_id: str, *, verified_only: bool = True
    ) -> dict[str, Any]:
        """The Phase 17 pairs this dataset yields — corrections over failures."""
        if self.rlvr.critique_dataset(dataset_version_id) is None:
            raise KeyError(f"no critique dataset {dataset_version_id!r}")
        return self.rlvr.to_preference_pairs(
            dataset_version_id, verified_only=verified_only
        )

    # -- configuration, planning and dry runs ------------------------------------

    def estimate_rlvr(self, config: Mapping[str, Any]) -> dict[str, Any]:
        """Price an RLVR configuration without starting anything."""
        return self.rlvr.estimate_config(dict(config or {}))

    def rlvr_pipeline(
        self,
        config: Mapping[str, Any] | None = None,
        *,
        tasks: Sequence[Mapping[str, Any]] = (),
        dataset_version: str = "",
    ) -> dict[str, Any]:
        """Plan the ten RLVR stages for this configuration and task set."""
        return self.rlvr.pipeline_plan(config, tasks=tasks, dataset_version=dataset_version)

    def dry_run_rlvr(
        self,
        config: Mapping[str, Any] | None = None,
        *,
        tasks: Sequence[Mapping[str, Any]] = (),
        dataset_version: str = "",
        labels: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """Simulate all ten stages on deterministic inputs; train nothing."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        return self.rlvr.dry_run(
            config=config,
            tasks=tasks,
            dataset_version=dataset_version,
            labels=labels,
        )

    # -- runs --------------------------------------------------------------------

    def rlvr_runs(self, *, status: str = "", limit: int = 50) -> dict[str, Any]:
        found = self.rlvr.rlvr_runs(status=status, limit=limit)
        return {"runs": [item.to_dict() for item in found], "count": len(found)}

    def rlvr_run(self, run_id: str) -> dict[str, Any]:
        run = self.rlvr.run(run_id)
        if run is None:
            raise KeyError(f"no RLVR run {run_id!r}")
        return run.to_dict()

    def create_rlvr_run(
        self,
        model: str,
        dataset_version: str,
        *,
        config: Mapping[str, Any] | None = None,
        name: str = "",
    ) -> dict[str, Any]:
        """Validate an RLVR configuration and critique dataset, store a CREATED run."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        try:
            run = self.rlvr.create_run(model, dataset_version, config=config, name=name)
        except (TypeError, ValueError) as exc:
            return {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
        return {"ok": True, "run": run.to_dict()}

    def estimate_rlvr_run(self, run_id: str) -> dict[str, Any]:
        """Re-price a stored RLVR run against the machine as it is NOW."""
        return self.rlvr.estimate_run(run_id)

    async def start_rlvr_run(
        self, run_id: str, *, override: bool = False, confirm: bool = False
    ) -> dict[str, Any]:
        """Validate, estimate and run — off the event loop, never blocking it.

        The rails are Phase 16's, unchanged: an UNSAFE estimate is refused unless
        this deployment allows an override AND the caller asked for one, a real
        (non-dry-run) configuration needs an explicit confirmation, and a real
        run also needs a wired runner — the mock cannot stand in for one.
        """
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        if override and not self.config.rlvr.allow_unsafe:
            return {
                "ok": False,
                "refused": True,
                "run_id": run_id,
                "reason": (
                    "overriding an unsafe resource estimate is not allowed in this "
                    "installation (NOVACONTROL_RLVR_ALLOW_UNSAFE)"
                ),
            }
        return await asyncio.to_thread(
            self.rlvr.start, run_id, override=override, confirm=confirm
        )

    async def resume_rlvr_run(
        self, run_id: str, *, checkpoint_id: str = ""
    ) -> dict[str, Any]:
        """Continue a paused/failed/cancelled RLVR run from a checkpoint."""
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        return await asyncio.to_thread(
            self.rlvr.resume, run_id, checkpoint_id=checkpoint_id
        )

    def pause_rlvr_run(self, run_id: str) -> dict[str, Any]:
        """Ask a running RLVR run to stop at its next step."""
        return self.rlvr.pause(run_id)

    def cancel_rlvr_run(self, run_id: str) -> dict[str, Any]:
        """End an RLVR run: a live one at its next step, a stored one now."""
        return self.rlvr.cancel(run_id)

    def rlvr_checkpoints(self, run_id: str) -> dict[str, Any]:
        """Every checkpoint row of one RLVR run, with loadability and size."""
        if self.rlvr.runs.get(run_id) is None:
            return {
                "ok": False,
                "reason": f"no run {run_id!r}",
                "checkpoints": [],
                "count": 0,
            }
        found = self.rlvr.checkpoints(run_id)
        return {"ok": True, "checkpoints": list(found), "count": len(found)}

    async def evaluate_rlvr_run(
        self,
        run_id: str,
        *,
        base: Any = None,
        candidate: Any = None,
        sft: Any = None,
        preference: Any = None,
        dataset_version: str = "",
        split: str = "test",
        tolerance: float | None = None,
    ) -> dict[str, Any]:
        """Base, SFT and preference models against the RLVR candidate.

        Phase 18's comparison, unchanged: the run's verifiable reward is recorded
        BESIDE the comparison and never used as its verdict, because a model that
        learned to earn a bigger number has not thereby been shown to be better
        at anything.
        """
        if not self._rlvr_enabled():
            return self._rlvr_disabled()
        return await asyncio.to_thread(
            self.rlvr.evaluate_run,
            run_id,
            base=base,
            candidate=candidate,
            sft=sft,
            preference=preference,
            dataset_version=dataset_version,
            split=split,
            tolerance=tolerance,
        )

    def rlvr_evaluation(
        self,
        *,
        verifications: Sequence[Mapping[str, Any]] = (),
        labels: Mapping[str, str] | None = None,
        critiques: Sequence[Mapping[str, Any]] = (),
        expected_categories: Mapping[str, str] | None = None,
        integrity: Sequence[Mapping[str, Any]] = (),
        dataset_version: str = "",
        run_id: str = "",
    ) -> dict[str, Any]:
        """The verifier-side evaluation: accuracy, agreement, false readings.

        Reads observations and labels that were recorded BEFORE the call — the
        evaluator has no way to invent a truth to score against, and a call with
        no labels reports zero labelled cases rather than a perfect score.
        """
        from novacontrol.rlhf.models import RewardIntegrityCheck
        from novacontrol.rlvr import CritiqueResult, VerificationResult

        evaluator = RLVREvaluator()
        results = tuple(VerificationResult.from_dict(dict(item)) for item in verifications)
        rows = tuple(CritiqueResult.from_dict(dict(item)) for item in critiques)
        checks = tuple(RewardIntegrityCheck.from_dict(dict(item)) for item in integrity)
        return {
            "ok": True,
            "evaluation": evaluator.evaluate(
                results=results,
                ground_truth=dict(labels or {}),
                critiques=rows,
                expected_categories=dict(expected_categories or {}),
                integrity=checks,
                run_id=run_id,
                dataset_version=dataset_version,
            ).to_dict(),
        }

    # ── Phase 14: execution mode, privacy, resources, cost and diagnostics ──

    @property
    def execution_mode(self) -> ExecutionMode:
        """The operator's current execution mode."""
        return self.privacy.mode

    def _apply_execution_mode(self) -> dict[str, Any]:
        """Point the ONE cloud switch at the policy, and say what it decided.

        Called at boot and again whenever the operator changes the mode or a
        control: the brain learns whether its cloud slot may be used, and the
        answer comes from the policy rather than from a second reading of the
        settings that could disagree with it.
        """
        allowed = self.brain.set_cloud_allowed(
            self.privacy.allows(PrivacyAction.CLOUD_MODEL)
        )
        # Explore holds its own synthesis provider, so closing the cloud slot
        # must re-sync it too: without this, a research report would still be
        # synthesized by the cloud provider the execution mode just closed
        # (Chat would be local while Explore kept reaching out).
        self._sync_explore_provider()
        # The router applies the SAME cloud switch: a closed slot cannot be
        # reached through a fallback chain either.
        self._sync_model_router()
        return {
            "mode": self.privacy.mode.value,
            "cloud_allowed": allowed,
            "brain_mode": self.brain.mode,
            "effective_mode": self.brain.effective_mode,
        }

    def privacy_status(self) -> dict[str, Any]:
        """The policy as it stands, and what each outbound action would be told."""
        return {
            "mode": self.privacy.mode.value,
            "controls": self.privacy.controls.to_dict(),
            "cloud_brain_allowed": self.brain.cloud_allowed,
            "brain_mode": self.brain.mode,
            "effective_brain": self.brain.effective_mode,
            "actions": {
                action.value: self.privacy.evaluate(action).to_dict()
                for action in PrivacyAction
            },
            "denied": [
                action.value for action in PrivacyAction if not self.privacy.allows(action)
            ],
        }

    async def apply_privacy_settings(
        self,
        *,
        execution_mode: str | None = None,
        allow_cloud: bool | None = None,
        allow_external_search: bool | None = None,
        allow_external_tools: bool | None = None,
        allow_telemetry: bool | None = None,
        allow_remote_model: bool | None = None,
    ) -> dict[str, Any]:
        """Apply and persist a privacy change, then re-point the cloud switch.

        Settings, the live policy and the brain are updated in that order, so
        the persisted intent and the running policy end up saying the same
        thing — the same order the audit settings follow. Awaitable because a
        mode change is announced on the one event bus.
        """
        settings = self.settings.update(
            execution_mode=execution_mode,
            privacy_allow_cloud=allow_cloud,
            privacy_allow_external_search=allow_external_search,
            privacy_allow_external_tools=allow_external_tools,
            privacy_allow_telemetry=allow_telemetry,
            privacy_allow_remote_model=allow_remote_model,
        )
        self.privacy.update(
            controls=PrivacyControls(
                allow_cloud=settings.privacy_allow_cloud,
                allow_external_search=settings.privacy_allow_external_search,
                allow_external_tools=settings.privacy_allow_external_tools,
                allow_telemetry=settings.privacy_allow_telemetry,
                allow_remote_model=settings.privacy_allow_remote_model,
                sensitive_data_redaction=settings.audit_redact_sensitive,
            ),
            mode=settings.execution_mode,
        )
        applied = self._apply_execution_mode()
        self._persist_settings()
        await self._announce(
            EventType.PRIVACY_MODE_CHANGED.value,
            mode=self.privacy.mode.value,
            controls=self.privacy.controls.to_dict(),
            cloud_allowed=applied.get("cloud_allowed"),
            brain_mode=self.brain.mode,
        )
        return self.privacy_status()

    def _persist_settings(self) -> None:
        """Mirror the user settings into the state store; never breaks a caller."""
        if self.state_store is None:
            return
        try:
            self.state_store.write("settings", self.settings.to_dict())
        except Exception:  # a persistence failure must not fail the request
            pass

    def resource_status(self) -> dict[str, Any]:
        """The governor's reading of this machine right now, with its reasons."""
        report = self.governor.report()
        assessment = report.get("assessment", {})
        # The specification's list includes "model memory estimates": the
        # resident models with the size the model layer knows for each one
        # (measured when the runtime reports it, the loader's estimate
        # otherwise) — `None` stays `None` rather than becoming a zero.
        loaded = assessment.get("loaded_models", ()) or ()
        sizes = [
            {
                "model": str(name),
                "size_bytes": self.model_manager.model_size_bytes(str(name)),
            }
            for name in loaded
        ]
        return {
            "level": assessment.get("level"),
            "reasons": list(assessment.get("reasons", ())),
            **report,
            "loaded_model_sizes": sizes,
            "execution_mode": self.privacy.mode.value,
        }

    def estimate_cost(self, request: str) -> dict[str, Any]:
        """Phase 14.6: the cost estimate for a request and its routing hint."""
        estimate = self.cost_estimator.estimate(request)
        return {**estimate.to_dict(), "route_hint": self.cost_estimator.route_hint(estimate)}

    def _benchmark_reading(self) -> dict[str, Any]:
        """The machine, sampled for one benchmark row: measured, or omitted."""
        monitor = self.hardware_monitor
        reading: dict[str, Any] = {}
        total = monitor.total_ram_bytes()
        available = monitor.available_ram_bytes()
        if total is not None and available is not None:
            reading["ram_bytes"] = max(0, total - available)
        gpu = monitor.gpu()
        if gpu.get("available"):
            percent = gpu.get("percent")
            if isinstance(percent, (int, float)):
                reading["gpu_utilization"] = float(percent)
            memory = gpu_memory_bytes(gpu)
            if memory is not None:
                reading["gpu_memory_bytes"] = memory[0]
        if bool(monitor.npu().get("available")):
            reading["npu_available"] = True
        return reading

    async def benchmark_model(
        self, model: str, tasks: Sequence[str], *, category: str
    ) -> dict[str, Any]:
        """Measure a model on tasks through the provider this build already uses.

        The runner is the brain's own completion provider, so what is measured
        is what a real request would get rather than a second code path built
        for the benchmark. A provider that cannot answer still produces
        records: the failure is one of the specification's figures.
        """
        provider = self.brain.completion_provider
        complete = getattr(provider, "complete", None)

        async def runner(prompt: str, _category: str) -> BenchmarkCompletion:
            if complete is None:
                raise RuntimeError("the configured provider cannot run a benchmark")
            answer = await complete([{"role": "user", "content": prompt}], max_tokens=256)
            return BenchmarkCompletion(text=str(answer))

        records = await self.benchmark.run(
            model,
            list(tasks),
            category=category,
            runner=runner,
            provider=str(getattr(provider, "name", "") or ""),
        )
        return {
            "model": model,
            "category": category,
            "records": [record.to_dict() for record in records],
            "report": self.benchmark.report(),
        }

    def benchmark_status(self) -> dict[str, Any]:
        """Stored measurements and the measured comparison, per category."""
        return self.benchmark.report()

    async def diagnostics_report(self, *, only: Sequence[str] | None = None) -> dict[str, Any]:
        """Run the Phase 14.7 roster and return the structured report."""
        rows = await self.diagnostics.run(only=only)
        report = self.diagnostics.to_dict(rows)
        report["execution_mode"] = self.privacy.mode.value
        return report

    def diagnostics_lines(self) -> tuple[str, ...]:
        """The last roster run as the checklist a person reads."""
        return self.diagnostics.report_lines()

    def _register_diagnostics(self) -> None:
        """Register the Phase 14.7 roster against the services above.

        Registration order is report order — core, the machine, then the
        systems that may legitimately be absent — and every check reads what is
        ALREADY wired: no probe starts a runtime, a browser or a model just to
        answer the roster. A component that cannot be seen is reported UNKNOWN
        or SKIPPED rather than guessed at in either direction.
        """

        def row(
            name: str,
            status: HealthState,
            message: str,
            *,
            remediation: str = "",
            **metadata: Any,
        ) -> DiagnosticResult:
            return DiagnosticResult(
                component=name,
                status=status,
                message=message,
                remediation=remediation,
                metadata=dict(metadata),
            )

        def core() -> DiagnosticResult:
            return row(
                "Core",
                HealthState.OK,
                "the event bus and the runtime are up",
                activity_limit=getattr(self.activity, "limit", None),
            )

        def nlu() -> DiagnosticResult:
            catalog = self.intelligence.catalog
            size = len(catalog) if hasattr(catalog, "__len__") else None
            return row(
                "Fast NLU",
                HealthState.OK,
                "the deterministic NLU catalogue is loaded",
                intents=size,
            )

        def context() -> DiagnosticResult:
            return row(
                "Context",
                HealthState.OK,
                "memory and the shared chat transcript are wired",
                memory_store=type(self.memory).__name__,
            )

        def decision_engine() -> DiagnosticResult:
            provider = str(getattr(self.decision, "requested_provider", "") or "")
            return row(
                "Decision engine",
                HealthState.OK,
                f"route selection is answering ({provider or 'local'})",
                provider=provider,
            )

        def planner() -> DiagnosticResult:
            return row(
                "Planner",
                HealthState.OK,
                "the plan compiler, executor and verifier are wired",
                max_cycles=self.config.planning.max_cycles,
                max_step_attempts=self.config.planning.max_step_attempts,
            )

        def tools() -> DiagnosticResult:
            registered = len(self.tools.list())
            if registered == 0:
                return row(
                    "Tools",
                    HealthState.DEGRADED,
                    "no tools are registered",
                    remediation="install or enable the plugins that provide them",
                )
            return row(
                "Tools",
                HealthState.OK,
                f"{registered} tool(s) registered",
                registered=registered,
            )

        def vision() -> DiagnosticResult:
            provider = getattr(self.vision_manager, "provider", None)
            if provider is None:
                return row(
                    "Vision",
                    HealthState.OK,
                    "OCR and landmarks only; no vision model is configured",
                )
            return row(
                "Vision",
                HealthState.OK,
                "a vision provider is configured",
                provider=type(provider).__name__,
            )

        def ollama() -> DiagnosticResult:
            status = self.model_manager.runtime_status()
            name = status.provider or "the local runtime"
            if not status.reachable:
                return row(
                    "Ollama",
                    HealthState.DEGRADED,
                    f"{name} is not reachable",
                    remediation="start the local runtime and run this report again",
                    provider=status.provider,
                )
            return row(
                "Ollama",
                HealthState.OK,
                f"{name} answered; {len(status.loaded_models)} model(s) resident",
                provider=status.provider,
                resident=list(status.loaded_models),
            )

        def models() -> DiagnosticResult:
            report = self.model_manager.registry_report()
            known = int(report.get("known", 0))
            if known == 0:
                return row(
                    "Models",
                    HealthState.DEGRADED,
                    "no models are declared or discovered",
                    remediation="pull a model into the local runtime, or declare it",
                )
            return row(
                "Models",
                HealthState.OK,
                f"{known} model(s) known",
                known=known,
                declared=int(report.get("declared", 0)),
            )

        def model_manager() -> DiagnosticResult:
            status = self.model_manager.runtime_status()
            if not status.reachable:
                return row(
                    "Model manager",
                    HealthState.DEGRADED,
                    "the local model runtime is not reachable",
                    remediation="start the local runtime, then retry provider reconnect",
                    active_model=status.active_model,
                    resident=list(status.loaded_models),
                    available_ram_bytes=status.available_memory_bytes,
                )
            return row(
                "Model manager",
                HealthState.OK,
                "capability selection, keep-alive and resident limits are active",
                active_model=status.active_model,
                resident=list(status.loaded_models),
                available_ram_bytes=status.available_memory_bytes,
            )

        def gpu() -> DiagnosticResult:
            reading = self.hardware_monitor.gpu()
            if not reading.get("available"):
                reason = str(reading.get("reason", "") or "no probe reported one")
                return row("GPU", HealthState.UNKNOWN, f"no GPU reading is available ({reason})")
            memory = gpu_memory_bytes(reading)
            return row(
                "GPU",
                HealthState.OK,
                "a GPU is detected and reporting",
                utilization=reading.get("percent"),
                memory_used_bytes=memory[0] if memory else None,
                memory_total_bytes=memory[1] if memory else None,
            )

        def npu() -> DiagnosticResult:
            reading = self.hardware_monitor.npu()
            if not reading.get("available"):
                reason = str(reading.get("reason", "") or "no probe reported one")
                return row(
                    "NPU",
                    HealthState.UNKNOWN,
                    f"no NPU is visible to this build ({reason})",
                    remediation=(
                        "supply an NPU probe for this platform if the machine has one"
                    ),
                )
            return row(
                "NPU",
                HealthState.OK,
                "an NPU is present and detected",
                **{key: value for key, value in reading.items() if key != "available"},
            )

        def database() -> DiagnosticResult:
            if self.state_store is None:
                return row("Database", HealthState.SKIPPED, "no state store is configured")
            try:
                self.state_store.read("settings")
            except Exception as exc:
                return row(
                    "Database",
                    HealthState.FAILING,
                    f"the state store could not be read: {type(exc).__name__}",
                    remediation="check permissions on the data directory",
                )
            return row(
                "Database",
                HealthState.OK,
                "the state store reads and writes",
                kind=type(self.state_store).__name__,
            )

        def redis() -> DiagnosticResult:
            return row(
                "Redis",
                HealthState.SKIPPED,
                "not enabled in this build; nothing is asked of it",
            )

        def plugins() -> DiagnosticResult:
            installed = len(self.plugins.plugins())
            enabled = len(self.plugins.enabled_ids())
            rejected = len(self.plugins.rejected())
            if rejected:
                return row(
                    "Plugin system",
                    HealthState.DEGRADED,
                    f"{installed} plugin(s), {enabled} enabled, {rejected} rejected",
                    remediation="read the validation problems the plugin surface reports",
                    installed=installed,
                    enabled=enabled,
                    rejected=rejected,
                )
            return row(
                "Plugin system",
                HealthState.OK,
                f"{installed} plugin(s) installed, {enabled} enabled",
                installed=installed,
                enabled=enabled,
            )

        def knowledge() -> DiagnosticResult:
            sources = self.knowledge_engine.sources()
            stats = self.knowledge_engine.stats()
            return row(
                "Knowledge system",
                HealthState.OK,
                f"{len(sources)} source(s) indexed",
                sources=len(sources),
                chunks=stats.get("chunks") if isinstance(stats, Mapping) else None,
            )

        def scheduler() -> DiagnosticResult:
            if not self.config.automation.enabled:
                return row(
                    "Scheduler",
                    HealthState.SKIPPED,
                    "scheduled work is disabled in configuration",
                )
            ticker = self._automation_ticker
            running = ticker is not None and not ticker.done()
            report = self.automation_engine.to_dict()
            tasks = report.get("tasks", []) if isinstance(report, Mapping) else []
            count = len(tasks) if isinstance(tasks, list) else 0
            if not running:
                return row(
                    "Scheduler",
                    HealthState.DEGRADED,
                    f"{count} scheduled task(s); the background loop is not running",
                    remediation="start the application's background loop so due tasks run",
                    tasks=count,
                )
            return row(
                "Scheduler",
                HealthState.OK,
                f"{count} scheduled task(s); the loop is running",
                tasks=count,
                ticks=self._automation_ticks,
            )

        def permissions() -> DiagnosticResult:
            if self.risk.declared_for(AUTOMATION_RUN_SCOPE) is None:
                return row(
                    "Permissions",
                    HealthState.DEGRADED,
                    "the automation run scope is not declared",
                    remediation="declare automation.run in the risk layer",
                )
            return row(
                "Permissions",
                HealthState.OK,
                "the permission layer is answering and the run scope is declared",
            )

        def storage() -> DiagnosticResult:
            data_dir = self.data_dir
            if not data_dir.exists():
                return row(
                    "Storage",
                    HealthState.FAILING,
                    "the data directory does not exist",
                    remediation=f"create {data_dir}",
                )
            probe = data_dir / ".diagnostic-probe"
            try:
                probe.write_text("ok", encoding="utf-8")
                probe.unlink()
            except OSError as exc:
                return row(
                    "Storage",
                    HealthState.FAILING,
                    f"the data directory is not writable: {type(exc).__name__}",
                    remediation="fix permissions on the data directory",
                )
            free = shutil.disk_usage(data_dir).free
            gigabytes = free / (1024 ** 3)
            if free < 512 * 1024 * 1024:
                return row(
                    "Storage",
                    HealthState.DEGRADED,
                    f"only {gigabytes:.1f} GB free on the data volume",
                    remediation="free space before large ingests or model pulls",
                    free_bytes=free,
                )
            return row(
                "Storage",
                HealthState.OK,
                f"{gigabytes:.1f} GB free on the data volume",
                free_bytes=free,
            )

        def network() -> DiagnosticResult:
            try:
                with socket.socket() as probe:
                    probe.bind(("127.0.0.1", 0))
            except OSError as exc:
                return row(
                    "Network",
                    HealthState.DEGRADED,
                    f"no local loopback socket could be opened: {type(exc).__name__}",
                    remediation="check the machine's networking stack",
                )
            cloud = self.privacy.evaluate(PrivacyAction.CLOUD_MODEL)
            suffix = "" if cloud.allowed else "; external calls are closed by policy"
            return row(
                "Network",
                HealthState.OK,
                "local networking works" + suffix,
                external_allowed=self.privacy.mode.external_allowed,
                cloud_allowed=cloud.allowed,
            )

        def configuration() -> DiagnosticResult:
            settings = self.settings.settings
            return row(
                "Configuration",
                HealthState.OK,
                "the configuration loaded and validated",
                execution_mode=settings.execution_mode,
                brain_mode=settings.brain_mode,
                automation_tick_seconds=self.config.automation.tick_seconds,
                resources=self.config.resources.to_mapping(),
            )

        def training() -> DiagnosticResult:
            """The SFT subsystem: wired, and honest about what it cannot do.

            Missing training libraries are reported rather than installed, and
            the check reads the EXISTING capability reading — it never probes
            the runtime, so asking for diagnostics cannot load a torch.
            """
            if not self._training_enabled():
                return row(
                    "Training",
                    HealthState.SKIPPED,
                    "supervised fine-tuning is switched off in this installation",
                    enabled=False,
                    dry_run=self.training.default_config.dry_run,
                )
            capabilities = self.training.estimator.capabilities()
            missing = capabilities.missing_dependencies()
            if missing:
                return row(
                    "Training",
                    HealthState.DEGRADED,
                    "the SFT subsystem is wired; dry-run works, real training needs: "
                    + ", ".join(missing),
                    remediation=(
                        "pip install " + " ".join(missing)
                        + " to enable a real PEFT/LoRA run"
                    ),
                    enabled=True,
                    dry_run=self.training.default_config.dry_run,
                    backends=list(capabilities.backends),
                    training_dependencies_ready=capabilities.training_dependencies_ready,
                )
            return row(
                "Training",
                HealthState.OK,
                "the SFT subsystem is wired and its training dependencies are installed",
                enabled=True,
                dry_run=self.training.default_config.dry_run,
                backends=list(capabilities.backends),
            )

        def preference() -> DiagnosticResult:
            """The DPO/ORPO subsystem: wired, and honest about what it cannot do.

            Nothing here probes the runtime — the capability reading is the one
            the training row already took, so asking for diagnostics can never
            load a torch. A machine without the optional dependencies is
            DEGRADED (dry run, dataset validation and estimation all work), and
            an installation that switched preference optimization off is
            SKIPPED rather than broken.
            """
            defaults = self.preference.preference_defaults
            if not self._preference_enabled():
                return row(
                    "Preference optimization",
                    HealthState.SKIPPED,
                    "preference optimization is switched off in this installation",
                    enabled=False,
                    dry_run=defaults.dry_run,
                    algorithms=list(ALGORITHMS),
                )
            capabilities = self.preference.preference_estimator.capabilities()
            missing = capabilities.missing_dependencies()
            if missing:
                return row(
                    "Preference optimization",
                    HealthState.DEGRADED,
                    "the DPO/ORPO subsystem is wired; dry-run works, a real run "
                    "needs: " + ", ".join(missing),
                    remediation=(
                        "pip install " + " ".join(missing)
                        + " to enable a real PEFT/LoRA preference run"
                    ),
                    enabled=True,
                    dry_run=defaults.dry_run,
                    algorithm=defaults.algorithm,
                    algorithms=list(ALGORITHMS),
                    reviews_pending=self.preference.review_stats().get("pending", 0),
                )
            return row(
                "Preference optimization",
                HealthState.OK,
                "the DPO/ORPO subsystem is wired and its training dependencies are "
                "installed",
                enabled=True,
                dry_run=defaults.dry_run,
                algorithm=defaults.algorithm,
                algorithms=list(ALGORITHMS),
                reviews_pending=self.preference.review_stats().get("pending", 0),
            )

        self.diagnostics.register("Core", core, category="core")
        self.diagnostics.register("Fast NLU", nlu, category="core")
        self.diagnostics.register("Context", context, category="core")
        self.diagnostics.register("Decision engine", decision_engine, category="core")
        self.diagnostics.register("Planner", planner, category="core")
        self.diagnostics.register("Tools", tools, category="systems")
        self.diagnostics.register("Vision", vision, category="systems")
        self.diagnostics.register("Ollama", ollama, category="runtime")
        self.diagnostics.register("Models", models, category="runtime")
        self.diagnostics.register("Model manager", model_manager, category="runtime")
        self.diagnostics.register("GPU", gpu, category="hardware")
        self.diagnostics.register("NPU", npu, category="hardware")
        self.diagnostics.register("Database", database, category="data")
        self.diagnostics.register("Redis", redis, category="data")
        self.diagnostics.register("Plugin system", plugins, category="systems")
        self.diagnostics.register("Knowledge system", knowledge, category="data")
        self.diagnostics.register("Scheduler", scheduler, category="systems")
        self.diagnostics.register("Permissions", permissions, category="core")
        self.diagnostics.register("Storage", storage, category="platform")
        self.diagnostics.register("Network", network, category="platform")
        self.diagnostics.register("Configuration", configuration, category="platform")
        # Phase 16: the SFT subsystem reports presence, not eagerness: a machine
        # without the training libraries is DEGRADED (dry-run still works), and
        # an installation that switched training off is SKIPPED, not broken.
        self.diagnostics.register("Training", training, category="systems")
        # Phase 17: preference optimization reports presence on the same terms.
        # Its dependency story is DPO's reference model, so the row names the
        # objective and whether this run would keep a second copy of the weights.
        self.diagnostics.register(
            "Preference optimization", preference, category="systems"
        )

        def rlhf() -> DiagnosticResult:
            """The RLHF/RLAIF subsystem: wired, and honest about what it cannot do.

            Nothing here loads a model or probes a runtime: the capability
            reading is the one the training row already took. A machine without
            the optional dependencies is DEGRADED (planning, reward generation,
            dry runs and estimation all work), and an installation that switched
            RL off is SKIPPED rather than broken. The row names the policy
            optimizer, because "mock only" is the honest headline.
            """
            defaults = self.rlhf.rl_defaults
            if not self._rlhf_enabled():
                return row(
                    "RLHF / RLAIF",
                    HealthState.SKIPPED,
                    "RLHF/RLAIF is switched off in this installation",
                    enabled=False,
                    dry_run=defaults.dry_run,
                    modes=list(MODES),
                )
            capabilities = self.rlhf.rl_estimator.capabilities()
            missing = capabilities.missing_dependencies()
            payload = {
                "enabled": True,
                "dry_run": defaults.dry_run,
                "mode": defaults.mode,
                "algorithm": defaults.algorithm,
                "modes": list(MODES),
                "feedback_pending": len(self.rlhf.pending_feedback()),
                "disagreements": self.rlhf.disagreement_stats().get("rows", 0),
                "note": (
                    "only the mock policy optimizer ships in this phase: dry runs, "
                    "reward generation and evaluation all run; a real RL algorithm "
                    "is a future phase"
                ),
            }
            if missing:
                return row(
                    "RLHF / RLAIF",
                    HealthState.DEGRADED,
                    "the RLHF/RLAIF subsystem is wired; dry-run works, a real run "
                    "needs: " + ", ".join(missing),
                    remediation=(
                        "pip install " + " ".join(missing)
                        + " to enable a real training backend"
                    ),
                    **payload,
                )
            return row(
                "RLHF / RLAIF",
                HealthState.OK,
                "the RLHF/RLAIF subsystem is wired and its training dependencies "
                "are installed",
                **payload,
            )

        self.diagnostics.register("RLHF / RLAIF", rlhf, category="systems")

        def rlvr() -> DiagnosticResult:
            """The RLVR subsystem: verifiers, critiques, and what is missing.

            Nothing here loads a model or runs a check: the verifier count is the
            registry's, and the capability reading is the one the training row
            already took. A machine without the optional dependencies is
            DEGRADED (verification, critiques, datasets, planning and dry runs
            all work), and an installation that switched RLVR off is SKIPPED
            rather than broken. The row names the determinism policy, because
            "deterministic only" is the honest headline.
            """
            defaults = self.rlvr.rlvr_defaults
            if not self._rlvr_enabled():
                return row(
                    "RLVR",
                    HealthState.SKIPPED,
                    "RLVR is switched off in this installation",
                    enabled=False,
                    dry_run=defaults.dry_run,
                )
            metadata = self.rlvr.verifiers_registry.list()
            missing = self.rlvr.rl_estimator.capabilities().missing_dependencies()
            payload: dict[str, Any] = {
                "enabled": True,
                "dry_run": defaults.dry_run,
                "verifiers": len(metadata),
                "deterministic": sum(1 for item in metadata if item.deterministic),
                "deterministic_only": bool(defaults.verifiers.deterministic_only),
                "require_evidence": bool(defaults.reward.require_evidence),
                "critiques": len(self.rlvr.critiques.rows()),
                "corrections_pending": len(self.rlvr.corrections.pending()),
                "critique_datasets": len(self.rlvr.critique_datasets.rows()),
                "note": (
                    "verifiable rewards and critique learning are optional and "
                    "experimental: nothing starts automatically, no large model is "
                    "loaded, and a verifier can be disabled but never edited into "
                    "passing"
                ),
            }
            if missing:
                return row(
                    "RLVR",
                    HealthState.DEGRADED,
                    "the RLVR subsystem is wired; dry runs, verification and "
                    "critique datasets work, a real run needs: " + ", ".join(missing),
                    remediation=(
                        "pip install " + " ".join(missing)
                        + " to enable a real training backend"
                    ),
                    **payload,
                )
            return row(
                "RLVR",
                HealthState.OK,
                "the RLVR subsystem is wired and its training dependencies are "
                "installed",
                **payload,
            )

        self.diagnostics.register("RLVR", rlvr, category="systems")

    # ── Phase 34: trustworthy self-management ────────────────────────────

    def _register_phase34_diagnostics(self) -> None:
        """Register the operational components the Phase 14 roster did not name.

        These are live probes, not labels: the event-bus check performs a real
        publish round trip, the worker checks read the ticker tasks, the memory
        check reads the personal index's last load error, and the hardware check
        reads the governor's measured assessment. A component that is embedded
        without an HTTP server reports SKIPPED rather than pretending a server
        is running.
        """

        def row(
            name: str,
            status: HealthState,
            message: str,
            *,
            remediation: str = "",
            **metadata: Any,
        ) -> DiagnosticResult:
            return DiagnosticResult(
                component=name,
                status=status,
                message=message,
                remediation=remediation,
                metadata=dict(metadata),
            )

        async def event_bus() -> DiagnosticResult:
            try:
                result = await self.event_bus.emit(
                    "self_management.health_probe",
                    source="self-management",
                    probe="health",
                )
            except Exception as exc:
                return row(
                    "Event bus",
                    HealthState.FAILING,
                    f"the event bus could not publish a probe: {type(exc).__name__}",
                    remediation="inspect the event bus and its subscribers",
                )
            if result.failed:
                return row(
                    "Event bus",
                    HealthState.DEGRADED,
                    f"the probe published but {result.failed} subscriber(s) failed",
                    remediation="inspect the failing subscriber named by the bus",
                    delivered=result.delivered,
                    failed=result.failed,
                )
            return row(
                "Event bus",
                HealthState.OK,
                "a probe event completed its publish round trip",
                delivered=result.delivered,
            )

        def api_server() -> DiagnosticResult:
            surface = getattr(self, "api_surface", None)
            if surface is None:
                return row(
                    "API server",
                    HealthState.SKIPPED,
                    "this process is embedded without an HTTP application",
                )
            routes = len(getattr(surface, "routes", ()))
            started = bool(getattr(self, "api_server_started", False))
            if not started:
                return row(
                    "API server",
                    HealthState.DEGRADED,
                    f"{routes} route(s) declared but the HTTP startup signal has not arrived",
                    remediation="start the API server or inspect its startup hook",
                    routes=routes,
                )
            return row(
                "API server",
                HealthState.OK,
                f"the HTTP surface is started with {routes} declared route(s)",
                routes=routes,
            )

        def desktop_interface() -> DiagnosticResult:
            static_dir = Path(__file__).resolve().parents[0] / "web" / "static"
            index = static_dir / "index.html"
            if not index.is_file():
                return row(
                    "Desktop interface",
                    HealthState.FAILING,
                    f"the interface entry point is missing: {index}",
                    remediation="restore the web/static assets from the installation",
                )
            scripts = len(tuple((static_dir / "js").glob("*.js")))
            return row(
                "Desktop interface",
                HealthState.OK,
                f"the interface assets are readable ({scripts} module(s))",
                static_dir=str(static_dir),
                scripts=scripts,
            )

        def agent_execution() -> DiagnosticResult:
            agents = self.agent_registry.list()
            if not agents:
                return row(
                    "Agent execution",
                    HealthState.DEGRADED,
                    "no agents are registered",
                    remediation="install the specialist agents this build expects",
                )
            return row(
                "Agent execution",
                HealthState.OK,
                f"{len(agents)} agent(s) are registered and runnable",
                agents=[agent.name for agent in agents],
            )

        def memory_services() -> DiagnosticResult:
            snapshot = self.personal_memory.snapshot()
            error = str(snapshot.get("last_error", "") or "")
            if error:
                return row(
                    "Memory services",
                    HealthState.FAILING,
                    f"the personal memory service reported: {error}",
                    remediation="reload the memory index; stored records are preserved",
                    records=snapshot.get("records", 0),
                )
            return row(
                "Memory services",
                HealthState.OK,
                f"the personal memory index is loaded with {snapshot.get('records', 0)} record(s)",
                records=snapshot.get("records", 0),
            )

        def background_workers() -> DiagnosticResult:
            tickers = {
                "automation": getattr(self, "_automation_ticker", None),
                "operations": getattr(self, "_operations_ticker", None),
            }
            expected = []
            if self.config.automation.enabled:
                expected.append("automation")
            if getattr(self.operations, "enabled", False):
                expected.append("operations")
            if not expected:
                return row(
                    "Background workers",
                    HealthState.SKIPPED,
                    "background work is disabled by configuration",
                )
            stopped = [
                name
                for name in expected
                if (ticker := tickers.get(name)) is None or ticker.done()
            ]
            if stopped:
                return row(
                    "Background workers",
                    HealthState.DEGRADED,
                    "background worker(s) are not running: " + ", ".join(stopped),
                    remediation="restart the approved background worker",
                    stopped=stopped,
                )
            return row(
                "Background workers",
                HealthState.OK,
                "the configured background loops are running",
                workers=expected,
                operations_ticks=getattr(self, "_operations_ticks", 0),
                automation_ticks=getattr(self, "_automation_ticks", 0),
            )

        def scheduled_workflows() -> DiagnosticResult:
            if not self.config.automation.enabled:
                return row(
                    "Scheduled workflows",
                    HealthState.SKIPPED,
                    "scheduled workflows are disabled by configuration",
                )
            report = self.automation_engine.to_dict()
            tasks = report.get("tasks", ()) if isinstance(report, Mapping) else ()
            count = len(tasks) if isinstance(tasks, (list, tuple)) else 0
            return row(
                "Scheduled workflows",
                HealthState.OK,
                f"the workflow store is readable with {count} scheduled task(s)",
                tasks=count,
            )

        def computer_operation() -> DiagnosticResult:
            status = self.computer.status()
            if not status.get("closed_loop"):
                return row(
                    "Computer operation",
                    HealthState.DEGRADED,
                    "the computer-operation supervisor is not reporting its closed loop",
                    remediation="inspect the computer operator before starting a task",
                )
            return row(
                "Computer operation",
                HealthState.OK,
                f"the supervisor is available with {status.get('active_count', 0)} active task(s)",
                active=status.get("active_count", 0),
                busy=bool(status.get("busy", False)),
                emergency_stops=status.get("emergency_stops", 0),
            )

        def hardware_manager() -> DiagnosticResult:
            report = self.governor.report()
            assessment = report.get("assessment", {})
            level = str(assessment.get("level", "unknown"))
            reasons = [str(item) for item in assessment.get("reasons", ())]
            if level == "critical":
                return row(
                    "Hardware manager",
                    HealthState.FAILING,
                    "the resource governor reports a critical machine reading",
                    remediation="; ".join(reasons) or "release memory before starting heavy work",
                    level=level,
                    reasons=reasons,
                )
            if level == "tight":
                return row(
                    "Hardware manager",
                    HealthState.DEGRADED,
                    "the resource governor reports a tight machine reading",
                    remediation="; ".join(reasons),
                    level=level,
                    reasons=reasons,
                )
            return row(
                "Hardware manager",
                HealthState.OK,
                "the resource governor reports an ample reading",
                level=level,
                reasons=reasons,
            )

        self.diagnostics.register("Event bus", event_bus, category="core")
        self.diagnostics.register("API server", api_server, category="platform")
        self.diagnostics.register("Desktop interface", desktop_interface, category="platform")
        self.diagnostics.register("Agent execution", agent_execution, category="systems")
        self.diagnostics.register("Memory services", memory_services, category="data")
        self.diagnostics.register("Background workers", background_workers, category="systems")
        self.diagnostics.register("Scheduled workflows", scheduled_workflows, category="systems")
        self.diagnostics.register("Computer operation", computer_operation, category="systems")
        self.diagnostics.register("Hardware manager", hardware_manager, category="hardware")

    def _self_management_metrics(self) -> dict[str, Any]:
        """The machine/queue readings the diagnosis layer uses, all measured."""
        free = self.hardware_monitor.available_ram_bytes()
        cpu = self.hardware_monitor.cpu_percent()
        operation_report = self.operations.status().get("report", {})
        try:
            import psutil

            process_rss = int(psutil.Process().memory_info().rss)
        except Exception:
            process_rss = None
        return {
            "free_ram_bytes": free,
            "critical_ram_bytes": int(self.config.resources.critical_free_ram_mb) * 1024 * 1024,
            "cpu_percent": cpu,
            "max_cpu_percent": float(self.config.resources.max_cpu_percent),
            "queue_depth": int(operation_report.get("ready", 0) or 0)
            + int(operation_report.get("waiting_approval", 0) or 0),
            "background_tasks": int(getattr(self, "_automation_ticks", 0))
            + int(getattr(self, "_operations_ticks", 0)),
            "process_rss_bytes": process_rss,
        }

    def _self_management_audit(self, **fields: Any) -> Any:
        """Write a recovery/maintenance record to the SAME audit trail."""
        return self.audit.record(**fields)

    def _self_management_notify(self, **fields: Any) -> Any:
        """Mirror a new incident into the Phase 30 notification centre."""
        return self.operations.notifications.notify(
            NotificationKind.MONITORED_CHANGE,
            str(fields.get("title", "NovaControl incident")),
            str(fields.get("body", "")),
            severity=str(fields.get("severity", "warning")),
            dedupe_key=str(fields.get("dedupe_key", "")),
            evidence=tuple(str(item) for item in fields.get("evidence", ())),
        )

    def _self_management_learning(self, payload: Mapping[str, Any]) -> Any:
        """Record one verified recovery as Phase 27 evidence (advisory only)."""
        verified = bool(payload.get("verified", False))
        outcome = str(payload.get("status", ""))
        evidence = self.continual.capture(
            goal=f"recover {payload.get('component', 'component')}: {payload.get('title', '')}",
            task_kind="self_management_recovery",
            source="self_management",
            route="recovery",
            context={
                "incident_id": str(payload.get("incident_id", "")),
                "action_id": str(payload.get("action_id", "")),
                "automatic": bool(payload.get("automatic", False)),
                "diagnosis_confidence": str(payload.get("confidence", "unknown")),
                "severity": str(payload.get("severity", "warning")),
            },
            verification={
                "passed": verified,
                "status": "passed" if verified else "failed",
                "reason": str(payload.get("detail", ""))[:500],
                "source": "live_component_probe",
            },
            errors=[] if verified else [str(payload.get("detail", outcome))[:500]],
            recoveries=[str(payload.get("action_id", ""))] if verified else [],
            attempts=1 if verified else 2,
            feedback="",
            verdict=outcome,
        )
        return self.continual.record(evidence)

    async def _self_management_agent_advice(
        self, component: str, evidence: Sequence[str]
    ) -> Mapping[str, Any]:
        """Optional Phase 28 second opinion; it can never authorize a recovery."""
        agent = self.agent_registry.first_by_role(AgentRole.DEBUG)
        if agent is None:
            return {"available": False, "reason": "no debug agent is registered"}
        task = AgentTask(
            goal=(
                f"Diagnose the degraded NovaControl component {component}. "
                "Use only the supplied evidence and recommend investigation steps; do not execute changes."
            ),
            role=AgentRole.DEBUG,
            metadata={
                "component": component,
                "evidence": list(evidence)[:10],
                "advisory_only": True,
                "authority": "central_permission_layer",
            },
        )
        response = await agent.handle_task(task)
        return {
            "available": True,
            "agent": agent.name,
            "role": agent.role.value,
            "report": response.to_dict(),
            "advisory_only": True,
            "authority": "advisory only; central permission layer retains recovery authority",
        }

    def _self_management_learning_advice(self, goal: str) -> Mapping[str, Any]:
        try:
            return self.continual.recommend(goal, task_kind="self_management_recovery").to_dict()
        except Exception:
            return {}

    async def _apply_self_management_configuration(
        self, payload: Mapping[str, Any]
    ) -> dict[str, Any]:
        """Apply a validated settings snapshot through the application's seams."""
        self.settings = SettingsManager.from_dict(dict(payload))
        current = self.settings.settings
        self.privacy.update(
            controls=PrivacyControls(
                allow_cloud=current.privacy_allow_cloud,
                allow_external_search=current.privacy_allow_external_search,
                allow_external_tools=current.privacy_allow_external_tools,
                allow_telemetry=current.privacy_allow_telemetry,
                allow_remote_model=current.privacy_allow_remote_model,
                sensitive_data_redaction=current.audit_redact_sensitive,
            ),
            mode=current.execution_mode,
        )
        self._apply_execution_mode()
        self.brain.set_mode(current.brain_mode)
        self._sync_explore_provider()
        self._sync_model_router()
        self.apply_audit_settings()
        self.apply_evaluation_settings()
        self.apply_training_settings()
        self.apply_preference_settings()
        self.apply_rlhf_settings()
        self.apply_rlvr_settings()
        self._persist_settings()
        return self.settings.to_dict()

    def _build_business_opportunities(self) -> BusinessOpportunityService:
        """Compose Phase 35 over Explore, knowledge, state and audit.

        Research is the EXISTING Explore service, not a second research stack.
        The resource snapshot is read from the same hardware monitor the model
        manager uses, so a feasibility claim and a load decision measure one
        machine. No heavyweight model is loaded to validate an opportunity.
        """

        async def research(query: str, limit: int) -> list[dict[str, Any]]:
            report = await self.explore.research(
                ExploreRequest(
                    topic=query,
                    depth="deep",
                    include_videos=False,
                    max_sources=max(1, min(10, int(limit))),
                )
            )
            return [
                {
                    "title": source.title,
                    "url": source.url,
                    "snippet": source.snippet or source.content[:600],
                    "source_type": source.source_type,
                    "retrieved_at": report.created_at.isoformat(),
                }
                for source in report.sources
            ]

        def resource_snapshot() -> dict[str, Any]:
            free = self.hardware_monitor.available_ram_bytes()
            total = self.hardware_monitor.total_ram_bytes()
            gpu = self.hardware_monitor.gpu()
            cpu = self.hardware_monitor.cpu_percent()
            return {
                "available_ram_gb": None if free is None else round(free / (1024**3), 2),
                "total_ram_gb": None if total is None else round(total / (1024**3), 2),
                "cpu_percent": cpu,
                "gpu_available": bool(gpu.get("available", False)),
                "source": "HardwareMonitor (same readings as the resource governor)",
            }

        async def ingest(text: str, title: str) -> Any:
            return await self.knowledge_engine.ingest_text(
                text,
                title=title,
                project="business",
            )

        return BusinessOpportunityService(
            store=self.state_store,
            research=research,
            audit=self._self_management_audit,
            publish=lambda type_, payload: self._announce_soon(type_, **dict(payload)),
            knowledge=ingest,
            resource_snapshot=resource_snapshot,
            actor="operator",
        )

    def _product_resource_snapshot(self) -> dict[str, Any]:
        free = self.hardware_monitor.available_ram_bytes()
        total = self.hardware_monitor.total_ram_bytes()
        gpu = self.hardware_monitor.gpu()
        return {
            "available_ram_gb": None if free is None else round(free / (1024**3), 2),
            "total_ram_gb": None if total is None else round(total / (1024**3), 2),
            "cpu_percent": self.hardware_monitor.cpu_percent(),
            "gpu_available": bool(gpu.get("available", False)),
            "source": "HardwareMonitor (same readings as the resource governor)",
        }

    def _probe_product_environment(self, environment: Mapping[str, Any]) -> dict[str, Any]:
        """Validate only what is actually observable: workspace and runtime.

        Dependencies and a product build are separate evidence. This probe does
        not install anything and does not claim a build succeeded.
        """
        workspace = Path(str(environment.get("workspace_path", "")))
        if not workspace.is_dir():
            return {
                "validated": False,
                "scope": "workspace_and_runtime",
                "output": "The isolated product workspace is missing.",
            }
        language = str(environment.get("language", "python")).lower()
        if language in {"python", "py"}:
            runtime = sys.executable
            available = bool(runtime) and Path(runtime).exists()
        elif language in {"javascript", "js", "node"}:
            runtime = shutil.which("node") or ""
            available = bool(runtime)
        else:
            runtime = ""
            available = False
        return {
            "validated": bool(available),
            "scope": "workspace_and_runtime_only",
            "output": (
                f"Workspace {workspace} exists; runtime {runtime or 'not found'}. "
                "Dependencies and the product build are validated separately."
            ),
        }

    async def _run_product_tests(
        self,
        *,
        product_id: str,
        workspace_path: str,
        gate: Mapping[str, Any],
        test_command: str = "",
        timeout_seconds: float = 180.0,
    ) -> dict[str, Any]:
        """Run a product's pytest suite inside its isolated workspace.

        Only pytest suites are executed by the built-in runner. Security,
        dependency, lint and type-check gates are reported as not run unless the
        operator records real evidence from those tools; a passing unit suite is
        not relabelled as a security result.
        """
        del product_id
        gate_id = str(gate.get("id", ""))
        kind = str((gate.get("kinds") or [gate_id])[0])
        unsupported = {
            "security",
            "dependency",
            "secret_scan",
            "static_analysis",
            "type_check",
            "lint",
            "performance",
        }
        if gate_id in unsupported or kind in unsupported:
            return {
                "suite": str(gate.get("name", gate_id)),
                "kind": kind,
                "status": "not_run",
                "total": 0,
                "passed": 0,
                "failed": 0,
                "output": (
                    "The built-in runner only executes pytest suites. Record the real "
                    f"{gate_id} tool output separately; no result is fabricated here."
                ),
                "source": "builtin_pytest_runner",
            }
        root = Path(workspace_path).resolve()
        if not root.is_dir():
            raise ValueError("The product workspace does not exist.")
        raw_command = test_command.strip() or "python -m pytest"
        args = shlex.split(raw_command)
        if not args:
            raise ValueError("The test command is empty.")
        first = args[0].lower()
        if first in {"python", "python3", "py"}:
            args[0] = sys.executable
        elif first in {"pytest", "pytest.exe"}:
            args = [sys.executable, "-m", "pytest", *args[1:]]
        if args[:3] != [sys.executable, "-m", "pytest"]:
            return {
                "suite": str(gate.get("name", gate_id)),
                "kind": kind,
                "status": "not_run",
                "total": 0,
                "passed": 0,
                "failed": 0,
                "output": "The built-in runner accepts only `python -m pytest` commands.",
                "source": "builtin_pytest_runner",
            }
        unsafe = [
            arg
            for arg in args[3:]
            if ".." in arg
            or arg.startswith(("/", "\\"))
            or re.match(r"^[A-Za-z]:", arg)
            or arg.startswith(("--rootdir", "--confcutdir", "--basetemp", "-c", "-p"))
        ]
        if unsafe:
            raise ValueError("The test command points outside the isolated workspace.")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "TEMP": os.environ.get("TEMP", ""),
            "TMP": os.environ.get("TMP", ""),
            "PYTHONPATH": str(root),
            "PYTHONDONTWRITEBYTECODE": "1",
            "NOVACONTROL_DISABLE_OLLAMA": "1",
        }
        proc = await asyncio.create_subprocess_exec(
            *args,
            cwd=str(root),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        try:
            raw_output, _ = await asyncio.wait_for(
                proc.communicate(), timeout=max(5.0, min(float(timeout_seconds), 600.0))
            )
        except TimeoutError:
            proc.kill()
            await proc.communicate()
            return {
                "suite": str(gate.get("name", gate_id)),
                "kind": kind,
                "status": "error",
                "total": 0,
                "passed": 0,
                "failed": 0,
                "output": "The product test command exceeded its time budget.",
                "source": "builtin_pytest_runner",
            }
        output = (raw_output or b"").decode("utf-8", errors="replace")[-12000:]
        passed_match = re.search(r"(\d+) passed", output)
        failed_match = re.search(r"(\d+) failed", output)
        error_match = re.search(r"(\d+) error", output)
        passed = int(passed_match.group(1)) if passed_match else 0
        failed = int(failed_match.group(1)) if failed_match else 0
        errors = int(error_match.group(1)) if error_match else 0
        total = passed + failed + errors
        if proc.returncode == 5 or total == 0:
            status = "not_run"
        elif proc.returncode == 0 and failed == 0 and errors == 0:
            status = "passed"
        else:
            status = "failed"
        return {
            "suite": str(gate.get("name", gate_id)),
            "kind": kind,
            "status": status,
            "total": total,
            "passed": passed,
            "failed": failed + errors,
            "skipped": 0,
            "command": raw_command,
            "output": output,
            "source": "builtin_pytest_runner",
        }

    def _build_customer_growth(self) -> CustomerService:
        """Compose Phase 37 over the Phase 36 product reader and shared seams."""
        return CustomerService(
            store=self.state_store,
            products=self.product_pipeline.detail,
            publish=lambda type_, payload: self._announce_soon(type_, **dict(payload)),
            audit=self.audit.record,
            memory=lambda **kwargs: self.memory.remember(MemoryNamespace.PROJECT, **kwargs),
            knowledge=lambda text, title: self.knowledge_engine.ingest_text(
                text, title=title, project="customer"
            ),
            actor="operator",
        )

    def _build_portfolio_manager(self) -> PortfolioService:
        """Compose Phase 39 over existing venture, product, customer and finance readers."""
        return PortfolioService(
            store=self.state_store,
            finance=self.business_finance,
            products=self.product_pipeline.detail,
            opportunities=self.business_opportunities.detail,
            customers=self.customer_growth.detail,
            publish=lambda type_, payload: self._announce_soon(type_, **dict(payload)),
            audit=self.audit.record,
            memory=lambda **kwargs: self.memory.remember(MemoryNamespace.PROJECT, **kwargs),
            knowledge=lambda text, title: self.knowledge_engine.ingest_text(
                text, title=title, project="portfolio"
            ),
            actor="operator",
        )

    def _build_business_finance(self) -> FinOpsService:
        """Compose Phase 38 over existing state and read-only Phase 35/36/37 links."""
        return FinOpsService(
            store=self.state_store,
            customers=self.customer_growth.detail,
            products=self.product_pipeline.detail,
            opportunities=self.business_opportunities.detail,
            publish=lambda type_, payload: self._announce_soon(type_, **dict(payload)),
            audit=self.audit.record,
            memory=lambda **kwargs: self.memory.remember(MemoryNamespace.PROJECT, **kwargs),
            knowledge=lambda text, title: self.knowledge_engine.ingest_text(
                text, title=title, project="finance"
            ),
            actor="operator",
        )

    def _build_product_pipeline(self) -> ProductService:
        """Compose Phase 36 over the real Phase 35 reports and agent registry."""
        return ProductService(
            store=self.state_store,
            opportunities=self.business_opportunities.detail,
            workspace_root=Path.cwd() / self.BUILD_WORKSPACE_DIRNAME / "products",
            agent_registry=self.agent_registry,
            test_runner=self._run_product_tests,
            environment_probe=self._probe_product_environment,
            resource_snapshot=self._product_resource_snapshot,
            publish=lambda type_, payload: self._announce_soon(type_, **dict(payload)),
            audit=self.audit.record,
            memory=lambda **kwargs: self.memory.remember(MemoryNamespace.PROJECT, **kwargs),
            knowledge=lambda text, title: self.knowledge_engine.ingest_text(
                text, title=title, project="product"
            ),
            actor="operator",
            max_parallel=4,
        )

    def _build_self_management(self) -> SelfManagementService:
        """Compose Phase 34 from the services already constructed above."""
        health = HealthCollector(
            self.diagnostics,
            metrics=self._self_management_metrics,
            event_bus=self.event_bus,
        )
        incidents = IncidentManager(
            store=self.state_store,
            publisher=lambda type_, **payload: self._announce_soon(type_, **payload),
            redactor=lambda value: self.audit.redactor.redact_value(value)[0],
        )
        configuration = ConfigurationManager(
            self.state_store,
            lambda: self.settings.to_dict(),
        )
        if not configuration.versions():
            configuration.snapshot(note="boot baseline")
        maintenance = MaintenanceService(
            self.data_dir,
            # Maintenance only needs the serialisable report; passing the
            # ConfigReport object made `dict(...)` fail silently inside preview.
            config_report=lambda: configuration.report().to_dict(),
        )
        registry = RecoveryRegistry()

        async def verify_configuration(incident: Any) -> dict[str, Any]:
            report = self.self_management.configuration.report()
            return {
                "healthy": report.valid,
                "status": "ok" if report.valid else "failing",
                "detail": "the restored configuration validates"
                if report.valid
                else "; ".join(report.issues),
                "component": "Configuration",
                "active_version": report.active_version,
            }

        async def verify(component: str) -> dict[str, Any]:
            result = await self.diagnostics.check(component)
            return {
                "healthy": result.status.healthy,
                "status": result.status.value,
                "detail": result.message,
                "component": component,
            }

        def verifier_for(name: str) -> Any:
            async def verify_component(incident: Any) -> dict[str, Any]:
                return await verify(name)

            return verify_component

        async def restart_workers(incident: Any) -> dict[str, Any]:
            self._start_automation_ticker()
            self._start_operations_ticker()
            await asyncio.sleep(0)
            return {
                "automation": self._automation_ticker is not None
                and not self._automation_ticker.done(),
                "operations": self._operations_ticker is not None
                and not self._operations_ticker.done(),
            }

        async def reconnect_provider(incident: Any) -> dict[str, Any]:
            status = self.model_manager.runtime_status()
            provider_id = str(self.model_manager.provider_name() or "ollama").lower()
            if status.reachable:
                self.model_router.providers.mark_recovered(provider_id)
                self._sync_model_router()
            return {
                "provider": provider_id,
                "reachable": bool(status.reachable),
                "detail": (
                    "provider answered its status probe"
                    if status.reachable
                    else "provider is still unreachable; it cannot be restarted from here"
                ),
            }

        async def reload_memory(incident: Any) -> dict[str, Any]:
            await self.personal_memory.load()
            return self.personal_memory.snapshot()

        async def restore_config(incident: Any) -> dict[str, Any]:
            report = self.self_management.configuration.report()
            target = next((row for row in report.versions if row.known_good), None)
            if target is None:
                raise RuntimeError("no known-good configuration snapshot is available")
            applied = await self._apply_self_management_configuration(target.settings)
            return {"restored_from": target.version, "settings": applied}

        self.risk.declare(
            "self_management.restart-scheduler",
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        self.risk.declare(
            "self_management.restart-background-workers",
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        self.risk.declare(
            "self_management.reconnect-model-manager",
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        self.risk.declare(
            "self_management.reconnect-provider",
            risk_level=RiskLevel.LOW,
            requires_confirmation=False,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        self.risk.declare(
            "self_management.reload-memory",
            risk_level=RiskLevel.MEDIUM,
            requires_confirmation=True,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        self.risk.declare(
            "self_management.restore-known-good-config",
            risk_level=RiskLevel.MEDIUM,
            requires_confirmation=True,
            reversible=True,
            destructive=False,
            external_side_effect=False,
        )
        registry.register(
            RecoveryAction(
                id="restart-scheduler",
                component="Scheduler",
                title="Restart the scheduled-work loop",
                description="Start the application's existing automation ticker if it is stopped.",
                risk=OperationalRiskLevel.LOW,
                automatic=True,
                requires_approval=False,
                timeout_seconds=5.0,
                cooldown_seconds=60.0,
                impact="Due scheduled work resumes; stored tasks and checkpoints are untouched.",
            ),
            restart_workers,
            lambda incident: verify("Scheduler"),
        )
        registry.register(
            RecoveryAction(
                id="restart-background-workers",
                component="Background workers",
                title="Restart background workers",
                description="Start the existing automation and operations loops if stopped.",
                risk=OperationalRiskLevel.LOW,
                automatic=True,
                requires_approval=False,
                timeout_seconds=5.0,
                cooldown_seconds=60.0,
                impact="Persistent operations resume; task checkpoints are preserved.",
            ),
            restart_workers,
            lambda incident: verify("Background workers"),
        )
        for component, action_id in (
            ("Ollama", "reconnect-provider"),
            ("Model manager", "reconnect-provider"),
        ):
            if component == "Model manager":
                action_id = "reconnect-model-manager"
            registry.register(
                RecoveryAction(
                    id=action_id,
                    component=component,
                    title="Reconnect the local model provider",
                    description="Re-probe the existing runtime and clear its cooling-down health state if it answers.",
                    risk=OperationalRiskLevel.LOW,
                    automatic=True,
                    requires_approval=False,
                    timeout_seconds=8.0,
                    cooldown_seconds=120.0,
                    impact="Future model requests can use the provider; no model is downloaded or loaded.",
                ),
                reconnect_provider,
                verifier_for(component),
            )
        for component, action_id in (
            ("Memory services", "reload-memory"),
            ("Context", "reload-context"),
        ):
            self.risk.declare(
                f"self_management.{action_id}",
                risk_level=RiskLevel.MEDIUM,
                requires_confirmation=True,
                reversible=True,
                destructive=False,
                external_side_effect=False,
            )
            registry.register(
                RecoveryAction(
                    id=action_id,
                    component=component,
                    title="Reload the memory index",
                    description="Re-read the existing personal knowledge index; no records are deleted.",
                    risk=OperationalRiskLevel.MEDIUM,
                    automatic=False,
                    requires_approval=True,
                    timeout_seconds=30.0,
                    cooldown_seconds=300.0,
                    impact="Memory recall is rebuilt from the stored data; a failed reload escalates.",
                ),
                reload_memory,
                verifier_for(component),
            )
        registry.register(
            RecoveryAction(
                id="restore-known-good-config",
                component="Configuration",
                title="Restore the latest known-good configuration",
                description="Apply a validated settings snapshot and record it as a new version.",
                risk=OperationalRiskLevel.MEDIUM,
                automatic=False,
                requires_approval=True,
                timeout_seconds=30.0,
                cooldown_seconds=300.0,
                impact="Runtime settings return to the last valid snapshot; invalid history is preserved.",
            ),
            restore_config,
            verify_configuration,
        )
        recovery = RecoveryManager(
            registry,
            incidents,
            permissions=self.risk,
            audit=self._self_management_audit,
            publisher=lambda type_, **payload: self._announce_soon(type_, **payload),
            # Manual approvals work out of the box; no action runs without an
            # explicit operator approval until the mode is raised to automatic.
            mode=AutonomyMode.CONTROLLED,
            max_actions_per_window=4,
            window_seconds=900.0,
        )
        return SelfManagementService(
            health=health,
            incidents=incidents,
            recovery=recovery,
            maintenance=maintenance,
            configuration=configuration,
            policy_store=self.state_store,
            audit=self._self_management_audit,
            notify=self._self_management_notify,
            apply_configuration=self._apply_self_management_configuration,
            learning=self._self_management_learning,
            learning_advice=self._self_management_learning_advice,
            agent_advice=self._self_management_agent_advice,
        )

    def _start_self_management_ticker(self) -> None:
        """Start the bounded Phase 34 monitor loop. Idempotent."""
        if self._self_management_ticker is not None and not self._self_management_ticker.done():
            return
        self._self_management_ticker = asyncio.get_running_loop().create_task(
            self._self_management_loop()
        )

    def _stop_self_management_ticker(self) -> None:
        ticker = self._self_management_ticker
        self._self_management_ticker = None
        if ticker is not None and not ticker.done():
            ticker.cancel()

    async def _self_management_loop(self) -> None:
        """Monitor on a slow cadence; one bad pass never stops the loop."""
        interval = self._self_management_interval
        while True:
            await asyncio.sleep(interval)
            try:
                await self.self_management.monitor()
                self._self_management_cycles += 1
            except asyncio.CancelledError:
                raise
            except Exception:
                continue

    async def self_management_health(self) -> dict[str, Any]:
        return await self.self_management.health_check(explain=True)

    def self_management_status(self) -> dict[str, Any]:
        return self.self_management.status()

    def _record_audit(
        self,
        *,
        task_id: str,
        text: str,
        decision_layer: Decision,
        understanding: Any,
        success: bool,
        route: str = "",
        payload: Mapping[str, Any] | None = None,
        latency_ms: float = 0.0,
        resources: Mapping[str, Any] | None = None,
    ) -> AuditRecord | None:
        """File one request in the audit trail.

        Everything here is read from what the request already produced — the
        decision that was made, the plan that was built, the state the executor
        published, the telemetry row that was just closed. Nothing is inferred
        and nothing is invented, and a failure to write the row is swallowed: an
        audit trail that can fail a request is a new way for the request to fail.
        """
        try:
            data = dict(payload or {})
            plan_steps = _audit_plan_steps(data)
            automation_id = _CURRENT_AUTOMATION.get()
            intent = ""
            understanding_intent = getattr(understanding, "intent", None)
            if understanding_intent is not None:
                intent = str(getattr(understanding_intent, "intent", ""))
            record = self.audit.record(
                task_id=task_id,
                user_request=text,
                outcome="completed" if success else "failed",
                automation_id=automation_id,
                source="automation" if automation_id else "request",
                route=route,
                intent=intent,
                decision=decision_layer.to_dict(),
                plan=plan_steps,
                tools=tuple(sorted({str(row.get("tool")) for row in plan_steps if row.get("tool")})),
                actions=tuple(str(row.get("action")) for row in plan_steps if row.get("action")),
                verification=_audit_verification(data, plan_steps),
                failures=tuple(
                    f"{row.get('step_id')}: {row.get('error')}" for row in plan_steps if row.get("error")
                ),
                recovery=tuple(
                    {"step_id": row.get("step_id"), "recovery": list(row.get("recovery") or ())}
                    for row in plan_steps
                    if row.get("recovery")
                ),
                model=str(getattr(decision_layer, "selected_model", "")),
                provider=str(getattr(decision_layer, "provider", "")),
                latency_ms=latency_ms,
                resources=dict(resources or {}),
                permission_decisions=_audit_permission_decisions(plan_steps),
            )
        except Exception:  # pragma: no cover - auditing never fails a request
            return None
        self._announce_soon(EventType.AUDIT_RECORDED, record_id=record.id, task_id=task_id)
        return record

    def _selection_for(
        self, request: BrainRequest, understanding: dict[str, Any]
    ) -> dict[str, Any]:
        """The tool selection for a plan, rebuilt from the structured reading.

        Rebuilt rather than carried as an object because the handler receives a
        payload: a selection that travelled as a dict is validated back into the
        structured intent, so a plan path can never act on a shape it merely
        assumed. A reading this handler cannot reconstruct yields an empty
        selection, which is reported rather than guessed.
        """
        intent = understanding.get("intent")
        resolved = resolve_intent(str(intent)) if intent else None
        if resolved is None:
            return {}
        selection = self.tool_selector.select(
            StructuredIntent(
                raw_input=request.text,
                normalized_input=str(understanding.get("normalized_input", "")),
                intent=resolved,
                action=str(understanding.get("action", "")),
                entities=dict(understanding.get("entities", {}) or {}),
                confidence=float(understanding.get("confidence", 0.0) or 0.0),
                requires_confirmation=bool(understanding.get("requires_confirmation", False)),
            )
        )
        return selection.to_dict()

    async def _handle_self_improvement(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        return "self_improvement", self.self_improvement.plan(text).to_dict()

    async def _handle_desktop(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        """Plan what the reading RESOLVED, never just the words it read.

        The understanding layer resolves "open it" to the application it stands
        for; the desktop parser cannot, so planning the raw words launched a
        program called "it". The resolved target is restated as the command the
        parser already accepts (see ``_command_with_resolved_references``).
        """
        return "desktop_automation", self.plan_desktop_command(
            _command_with_resolved_references(request.context.get("nlu"), text)
        )

    async def _handle_phone(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        return "phone_control", self.plan_phone_command(text)

    async def _handle_browser(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        """Plan the resolved browser command, for the same reason as desktop."""
        return "browser_automation", self.plan_browser_command(
            _command_with_resolved_references(request.context.get("nlu"), text)
        )

    async def _handle_memory(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        # Teach path: "remember this/that: …" stores the fact as durable
        # KNOWLEDGE, not just conversation history — so the Learn tab's
        # "what did I teach you" recall works across sessions. The SAME explicit
        # request also feeds the Phase 32 structured model with provenance.
        extracted = remember_explicit_text(text)
        if extracted is not None:
            fact, category, kind = extracted
            taught = await self.teach_knowledge(fact, source="chat")
            personal = await self.personal_memory.remember(
                fact,
                category=category,
                kind=kind,
                source_type=KnowledgeSource.USER,
                source="chat",
            )
            return "memory", {
                "mode": "memory_store",
                "message": taught["message"],
                "memory": taught["memory"],
                "personal": personal.to_dict(),
                "results": [],
            }
        # Recall path: structured personal knowledge first (it carries validity,
        # confidence and provenance), then taught facts and conversation text.
        # handle_request already retrieved the bounded personal context for this
        # exact text; reuse its records rather than querying the same index twice.
        prefetched = request.context.get("personal_knowledge_hits")
        if isinstance(prefetched, (list, tuple)):
            personal_hits = tuple(prefetched)[:3]
        elif getattr(self, "personal_memory", None) is not None:
            personal_hits = await self.personal_memory.retrieve(
                text, access=KnowledgeAccess.user(), limit=3
            )
        else:
            personal_hits = ()
        taught = await self.list_knowledge(text, limit=3)
        conversation = await self.memory.retrieve(MemoryNamespace.CONVERSATION, text, limit=5)
        results = [r.record.to_dict() | {"score": r.score} for r in conversation]
        if personal_hits:
            best = personal_hits[0]
            return "memory", {
                "mode": "memory_recall",
                "message": (
                    f"From personal knowledge ({best.record.category.value}, "
                    f"{best.record.confidence:.2f} confidence): {best.record.content}"
                ),
                "personal": [hit.to_dict() for hit in personal_hits],
                "facts": taught["facts"],
                "results": results,
            }
        if taught["facts"]:
            # Surface the best taught fact directly when it clearly matches.
            best = taught["facts"][0]
            if best["score"] >= 3.0:
                return "memory", {
                    "mode": "memory_recall",
                    "message": f"You taught me: {best['text']}",
                    "facts": taught["facts"],
                    "results": results,
                }
        return "memory", {
            "mode": "memory_recall",
            "message": "I don't have personal or taught knowledge matching that yet — use the Learn tab or say 'remember this: …'.",
            "facts": [],
            "personal": [],
            "results": results,
        }

    async def _handle_project(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        project = self.projects.create_project(text[:60], description=text)
        return "project", project.to_dict()

    async def _handle_agent(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        # Agents receive a NARROW view: private and sensitive records are
        # excluded by KnowledgeAccess.agent(), and the project named in the
        # request scopes the retrieval further. The result is carried as task
        # metadata so a specialist can see exactly what was retrieved.
        project = str(request.context.get("project", "") or "")
        allowed = await self.personal_memory.retrieve(
            text, access=KnowledgeAccess.agent(project=project), limit=5
        )
        metadata = {
            "personal_knowledge": [hit.to_dict() for hit in allowed],
            "personal_knowledge_access": {
                "audience": "agent",
                "project": project,
                "private_excluded": True,
                "sensitive_excluded": True,
            },
        }
        response = await self.coordinator.delegate(
            AgentTask(text, metadata=metadata), self.agent_registry
        )
        return "agent", response.to_dict()

    # ── Deterministic and vision surfaces ─────────────────────────────────

    @property
    def _hardware_status(self) -> HardwareTelemetry:
        """The live machine reader, created once so CPU deltas have a baseline."""
        existing = getattr(self, "_hardware_status_reader", None)
        if existing is None:
            existing = HardwareTelemetry()
            self._hardware_status_reader = existing
        return cast(HardwareTelemetry, existing)

    async def _handle_system_status(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        """Answer a status question from the machine, never from a language model.

        A model has no access to this machine's RAM, CPU, or battery. Asking one
        would be slower, less accurate, and unable to carry the `available` flag
        the telemetry layer attaches to every metric it could not measure — so a
        measured reading is the only honest answer here.
        """
        understanding = request.context.get("nlu")
        kind = ""
        named: tuple[str, ...] = ()
        if isinstance(understanding, dict):
            kind = str(understanding.get("intent", ""))
            # Every metric the READING said was asked for ("check my RAM and
            # CPU" names two), so the answer covers the request instead of the
            # first half of it. Whitelisted against the metric vocabulary, which
            # is also the reader's own attribute set, so nothing else can be
            # read from a payload.
            parameters = understanding.get("parameters")
            if isinstance(parameters, dict):
                named = tuple(
                    str(item) for item in (parameters.get("metrics") or ()) if str(item)
                )
        metric_names = tuple(
            name for name in named if name in _METRIC_KINDS
        ) or _STATUS_METRICS.get(kind, _STATUS_METRICS["system_status"])
        reader = self._hardware_status
        metrics = {name: getattr(reader, name)() for name in metric_names}
        message = _status_message(kind, metric_names, metrics)
        return "system", {
            "deterministic": True,
            "message": message,
            "summary": message,
            "metrics": metrics,
            "measured_at": time.time(),
        }

    async def _handle_vision(self, request: BrainRequest, text: str) -> tuple[str, dict[str, Any]]:
        """Capture the screen and interpret it THROUGH THE VISION MANAGER.

        The order is the one Phase 6 exists for: capture, then READ (OCR, cheap
        and deterministic), then — only when the text cannot answer the question
        — the vision provider (a VLM configured in the Vision panel). The text
        chat model is never handed an image; a machine with no vision model
        still answers text questions and says so when it cannot.

        The user's own question travels with the capture: "describe the image on
        screen" and "why isn't the button working?" are the same pixels and
        different work, and a model handed the checklist alone answers the first
        one either way.

        A picture that came WITH the request is read instead of the screen: an
        attached image is what the question is about, and capturing the desktop
        would answer about the wrong pixels when the user attached the one they
        meant.
        """
        attached = str(request.context.get("image", "") or "").strip()
        captured = (
            {"screenshot": attached, "captured": True, "vision_model": True}
            if attached
            else await self.vision.capture_screen()
        )
        payload: dict[str, Any] = dict(captured)
        if not payload.get("captured"):
            payload.setdefault("summary", str(payload.get("message", "")))
            payload.setdefault("question_answered", False)
            await self._announce(
                EventType.VISION_COMPLETED.value,
                image=attached or "screen",
                answered=False,
                reason=str(payload.get("message", "")),
            )
            return "vision", payload
        question = self._vision_question(request)
        # Announced once the question is known and the capture is real: an event
        # that says "vision started" before there is anything to look at would
        # be a statement about an intention rather than about work.
        # Phase 7: the RAM-aware load runs BEFORE the VLM is asked to look. An
        # automatic request used to reach the runtime with the chat model still
        # resident — the conflict this layer exists to resolve — because only the
        # explicit load endpoint went through the manager. The acquisition is a
        # no-op when the model is already there, and a REFUSAL is a measurement
        # rather than a hiccup: the cheap path answers from the screen's text and
        # says the model was not loaded, instead of paging the machine to run a
        # model that does not fit.
        await self._announce(
            EventType.VISION_STARTED.value,
            image=str(payload["screenshot"]),
            question=question,
            attached=bool(attached),
        )
        model = self._vision_pipeline_model()
        outcome = await self._acquire_vision_model(model)
        allow_vlm = not (outcome is not None and outcome.refused)
        if outcome is not None:
            payload["model_lifecycle"] = outcome.to_dict()
        try:
            with self.intelligence.telemetry.stage("vision"):
                result = await self.analyze_image(
                    str(payload["screenshot"]), question=question, allow_vlm=allow_vlm
                )
        finally:
            if outcome is not None:
                await self._release_model(model)
            self._record_model_timings("vision", self._vision_provider_source())
        # The structured result IS the payload: image_type, detected_text,
        # ui_elements, errors, relevant_regions, summary, confidence — the shape
        # the planner and the UI read, rather than prose each re-parses.
        payload.update(result.to_dict())
        # The honest bit travels at the top level as well as inside metadata: a
        # client should not have to dig to see that nothing answered the
        # question, and the refusal case is exactly when that matters.
        payload["answered"] = result.answered
        payload["question_answered"] = bool(result.metadata.get("question_answered"))
        payload["vision_model"] = self.vision_manager.provider.available
        # `message` is what a person reads, and it is built from the result's OWN
        # provenance so it can never claim more than was actually determined.
        payload["message"] = self._vision_message(
            result,
            refused=outcome.reason if outcome is not None and outcome.refused else "",
        )
        await self._announce(
            EventType.VISION_COMPLETED.value,
            image=str(payload["screenshot"]),
            answered=bool(result.answered),
            image_type=str(payload.get("image_type", "")),
            model=str(getattr(outcome, "model", "") or ""),
        )
        return "vision", payload

    def reliability_status(self) -> dict[str, Any]:
        """What Phase 8 can verify, recover, control and refuse — as one readout.

        Reported rather than inferred: a caller (a UI, a doctor command) can see
        which checks this build has, how many retries it will spend, which
        tasks a control command would act on, and which risk policy is in
        force, instead of discovering them by watching something fail.
        """
        return {
            "verification": self.plan_verifier.report(),
            "recovery": {
                "max_attempts": self.recovery_engine.retry_policy.max_attempts,
                "alternatives": list(self.recovery_engine.alternatives()),
                "confirmation_available": self.recovery_engine.confirmation_available,
                "escalation_available": self.recovery_engine.escalation_available,
            },
            "tasks": [snapshot.to_dict() for snapshot in self.task_control.tasks()],
            "risk": self.risk.to_dict(),
        }

    # ──────────────────────────────────────────────────────────────────────
    # Phase 9: what this installation can do, declared by the layer that does it
    # ──────────────────────────────────────────────────────────────────────

    def _declare_actions(self) -> None:
        """Declare the plan steps THIS application carries out, once, next to
        the code that carries them out.

        ``_run_plan_step`` is the executor for these actions, so the application
        is the layer that knows them; a registry told about them by anyone else
        would be second-hand knowledge. Steps that dispatch to a TOOL are
        deliberately absent — the tool catalogue already declares them, and two
        tables for one fact is the duplication this registry exists to remove.
        """
        declare = self.capabilities.register_action
        declare(
            "read_metric",
            capability_id="system.read_metric",
            intent=IntentName.SYSTEM_INFO,
            description="Read a live hardware reading from this machine, never from a model.",
            inputs=("metric",),
            outputs=("metrics", "message"),
            tags=(
                "read", "metric", "ram", "memory", "cpu", "gpu", "disk",
                "battery", "temperature", "status",
            ),
            examples=(
                "How much RAM is free?",
                "What is my CPU usage?",
                "What's the battery level?",
            ),
        )
        declare(
            "locate_project",
            capability_id="developer.locate_project",
            description="Find a project directory on this machine, in bounded places.",
            inputs=("project",),
            outputs=("path",),
            tags=("find", "locate", "project", "directory", "folder", "repo", "workspace"),
            examples=("Find my novacontrol project.", "Where is the reports folder?"),
        )
        declare(
            "run_tests",
            capability_id="developer.run_tests",
            intent=IntentName.RUN_COMMAND,
            description="Run a located project's test suite and capture its exit code.",
            risk=RiskLevel.MEDIUM,
            permissions=("process.execute",),
            inputs=("scope",),
            outputs=("exit_code", "stdout", "stderr"),
            tags=("test", "tests", "suite", "pytest", "run", "check", "failing"),
            examples=("Run the test suite.", "Run my project's tests."),
        )
        declare(
            "run_command",
            capability_id="developer.run_command",
            intent=IntentName.RUN_COMMAND,
            description="Run a shell command the caller approved and capture its exit code.",
            risk=RiskLevel.MEDIUM,
            permissions=("process.execute",),
            inputs=("command",),
            outputs=("exit_code", "stdout", "stderr"),
            tags=("run", "command", "shell", "terminal", "tests", "build", "install"),
            examples=("Run the test suite.", "Run pip install -r requirements.txt."),
        )
        declare(
            "collect_output",
            capability_id="developer.collect_output",
            description="Capture the output of an upstream step once, and name it.",
            inputs=("depends_on",),
            outputs=("captured", "exit_code"),
            tags=("collect", "capture", "output", "log", "logs", "stdout"),
            examples=("Collect the output of the test run.",),
        )
        declare(
            "analyze_result",
            capability_id="developer.analyze_result",
            description="Read captured output and name what failed, deterministically.",
            inputs=("depends_on",),
            outputs=("failures", "summary"),
            tags=(
                "analyze", "analyse", "diagnose", "failure", "failures", "error",
                "errors", "log", "logs", "traceback", "why",
            ),
            examples=("Analyse the test output.", "Why did the suite fail?"),
        )
        declare(
            "summarize_result",
            capability_id="developer.summarize_result",
            intent=IntentName.SUMMARIZE,
            description="Summarise what a plan's steps found, in the order they ran.",
            inputs=("depends_on",),
            outputs=("summary",),
            tags=("summarize", "summarise", "report", "explain", "tell", "result"),
            examples=("Tell me what the run found.", "Summarise the diagnostics."),
        )
        # Phase 13: scheduling and running a stored automation are plan actions
        # this application carries out, so the registry is told about them here —
        # beside ``_run_plan_step``, the code that actually performs them.
        declare(
            "schedule_task",
            capability_id="automation.schedule",
            intent=IntentName.SCHEDULE_TASK,
            description=(
                "Store a request plus the schedule it states, to be run later "
                "through the normal request path."
            ),
            risk=RiskLevel.HIGH,
            permissions=(AUTOMATION_RUN_SCOPE,),
            inputs=("request",),
            outputs=("automation_id", "next_run_at", "status"),
            tags=(
                "schedule", "scheduled", "automation", "remind", "reminder", "later",
                "every", "daily", "weekly", "recurring", "recurringly",
            ),
            examples=(
                "Remind me at 6 PM to push my project.",
                "Every Monday generate a project report.",
            ),
        )
        declare(
            "run_automation",
            capability_id="automation.run_now",
            intent=IntentName.RUN_AUTOMATION,
            description="Run a stored automation's request through the normal request path.",
            risk=RiskLevel.HIGH,
            permissions=(AUTOMATION_RUN_SCOPE,),
            inputs=("request",),
            outputs=("automation_id", "status"),
            tags=("automation", "run", "trigger", "workflow", "saved"),
            examples=("Run my backup automation.",),
        )
        # A REAL gap, declared as one: a plan step that asks to reason is refused
        # by this executor (there is no local reasoning engine), so the registry
        # says so rather than advertising a capability that would fail.
        declare(
            "reason",
            capability_id="system.reason",
            description="Reason about a goal with no executor to carry it out.",
            availability=CapabilityAvailability.UNAVAILABLE,
            availability_reason=(
                "no executor carries reasoning locally; a step that asks to reason "
                "is escalated to a model instead"
            ),
            tags=("reason", "think", "infer"),
        )

    def _model_available(self, role: str) -> bool:
        """Whether a model that can serve ``role`` is usable right now.

        Answered by the layers that already decide this rather than from a list
        kept here: "vision" is what the vision pipeline's provider says it can
        carry, and every other role is a model DECLARING that capability in the
        registry the selection layer routes on, or a configured cloud provider —
        the same two ways a request actually gets an answer. A role nobody
        recognises, or a probe that raises, is not claimed to be available.
        """
        wanted = str(role or "").strip().lower()
        if not wanted:
            return True
        if wanted == "vision":
            try:
                return bool(self.vision_manager.status()["provider"]["available"])
            except Exception:  # pragma: no cover - a probe must never block a query
                return False
        capability = _MODEL_ROLE_CAPABILITIES.get(wanted)
        if capability is None:
            return False
        try:
            declared = any(
                capability in profile.capabilities
                for profile in self.model_manager.registry.all()
            )
        except Exception:  # pragma: no cover - a probe must never block a query
            declared = False
        return declared or bool(self.brain.cloud_provider_name)

    # ──────────────────────────────────────────────────────────────────────
    # Phase 9.1: the lifecycle vocabulary, published from the live path
    # ──────────────────────────────────────────────────────────────────────

    async def _announce(
        self,
        type_: EventType | str,
        /,
        *,
        correlation_id: str = "",
        **payload: Any,
    ) -> None:
        """Announce a lifecycle event, never failing the work it describes.

        ``emit`` already refuses to raise because a SUBSCRIBER failed; a payload
        that does not match its event's declared fields still raises, because
        that is a bug in this publisher rather than in a watcher. With no
        explicit correlation the event inherits the request being served, so
        depth costs nothing and no publisher has to thread an id around.
        """
        await self.event_bus.emit(
            type_,
            source="application",
            correlation_id=correlation_id or _CURRENT_REQUEST.get(),
            **payload,
        )

    def _announce_soon(
        self, type_: EventType | str, /, *, correlation_id: str = "", **payload: Any
    ) -> None:
        """Announce from a SYNCHRONOUS seam — a state transition, a planner.

        The payload is validated here, at the publisher, so a missing field
        raises where the mistake is instead of inside a task nobody is awaiting;
        the publish itself is scheduled when a loop is running and is a no-op
        otherwise, exactly like ``_bus_schedule``.

        ``source``, ``correlation_id`` and ``causation_id`` are RESERVED (the bus
        sets them for every event), so a payload field may not use those names —
        use a name that says what the value is (``selection_source``,
        ``image``) rather than passing something that cannot travel.
        """
        event = Event.of(
            type_,
            source="application",
            correlation_id=correlation_id or _CURRENT_REQUEST.get(),
            **payload,
        )
        self._bus_schedule(event)

    def _task_transition(self, snapshot: TaskSnapshot, previous: TaskState) -> None:
        """Publish a task's transition (the state machine's own observer).

        The state table names the event, with one reading the table cannot make:
        RUNNING entered out of PAUSED is a RESUME, not a start — publishing
        "started" for a task somebody had paused would be the kind of small lie
        a status channel must not tell.
        """
        state = str(snapshot.current_state)
        type_ = task_event_name(state)
        if type_ is None:
            return
        if type_ is EventType.TASK_STARTED and str(previous) == TaskState.PAUSED.value:
            type_ = EventType.TASK_RESUMED
        self._announce_soon(
            type_,
            task_id=snapshot.task_id,
            state=state,
            previous=str(previous),
            step=snapshot.current_step,
            parent_task_id=snapshot.parent_task_id,
        )

    async def _tool_event(self, type_: str, payload: Mapping[str, Any]) -> None:
        """The tool executor's sink: one event per tool call, as it happens."""
        await self._announce(type_, **dict(payload))

    def _tool_selected(self, selection: Any) -> None:
        """The selector's observer: which tool this request would reach, and why.

        Synchronous because a selection is: this announces the answer without
        making the selector wait for anyone to hear it.

        The selection's provenance is published as ``selection_source``, NOT
        ``source``: every event already carries a ``source`` (the publisher's
        own name) and a payload field that shadows it cannot be passed to
        ``Event.of`` at all.
        """
        self._announce_soon(
            EventType.TOOL_SELECTED,
            tool=str(getattr(selection, "tool", "")),
            capability=str(getattr(selection, "capability", "")),
            executor=str(getattr(selection, "executor", "")),
            selection_source=getattr(getattr(selection, "source", None), "value", ""),
            confidence=float(getattr(selection, "confidence", 0.0) or 0.0),
            availability=str(getattr(selection, "availability", "")),
            degraded=bool(getattr(selection, "degraded", False)),
            requires_confirmation=bool(getattr(selection, "requires_confirmation", False)),
        )

    async def _step_announcement(self, type_: str, payload: Mapping[str, Any]) -> None:
        """The plan executor's announcer: checks and recoveries, as they happen."""
        await self._announce(type_, **dict(payload))

    def _vision_provider_source(self) -> object | None:
        """The completion provider behind the vision pipeline's provider, if any.

        The pipeline wraps whatever can complete a multimodal message (see
        ``vision/providers.py``), and the wrapper is the only object that knows
        what it wrapped. The model's timing breakdown lives on the INNER provider,
        so it is read from there rather than assumed to be the chat brain's.
        """
        return getattr(self.vision_manager.provider, "source", None)

    def _vision_message(self, result: VisionResult, *, refused: str = "") -> str:
        """One honest line about what was determined, and by what.

        ``refused`` is the resource decision, when there was one: a machine that
        could not fit the vision model must not present its OCR answer as though
        no model was ever needed.
        """
        provenance = dict(result.metadata)
        answered = bool(provenance.get("question_answered"))
        if not result.answered:
            reason = str(provenance.get("reason", "no answer"))
            if refused:
                reason = f"{reason}; the vision model was not loaded — {refused}"
            return f"{result.summary} ({reason})"
        if provenance.get("escalated"):
            return f"Vision model report: {result.summary}"
        if answered and result.metadata.get("question"):
            return f"Answered from the screen's text: {result.summary}"
        return result.summary or "Screen captured, but nothing could be read from it."

    @staticmethod
    def _vision_question(request: BrainRequest) -> str:
        """What the user asked about the picture, in their own words.

        The NLU's goal when it read one (it is already the cleaned-up request),
        the raw text otherwise — but never for a bare "look at this" phrasing,
        where the words are the instruction rather than a question about the
        screen and would only confuse the model.
        """
        understanding = request.context.get("nlu")
        if isinstance(understanding, dict):
            goal = str(understanding.get("goal", "") or "").strip()
            if goal:
                return goal
        text = " ".join(request.text.split())
        return "" if _VISION_BARE_LOOK.search(text.lower()) else text

    _HANDLERS: dict[BrainIntent, _Handler] = {
        BrainIntent.CLARIFY: _handle_clarify,
        BrainIntent.CHAT: _handle_chat,
        BrainIntent.EXPLORE: _handle_explore,
        BrainIntent.PLAN: _handle_plan,
        BrainIntent.SELF_IMPROVEMENT: _handle_self_improvement,
        BrainIntent.DESKTOP_AUTOMATION: _handle_desktop,
        BrainIntent.PHONE_CONTROL: _handle_phone,
        BrainIntent.BROWSER_AUTOMATION: _handle_browser,
        BrainIntent.MEMORY: _handle_memory,
        BrainIntent.PROJECT: _handle_project,
        BrainIntent.SYSTEM_STATUS: _handle_system_status,
        BrainIntent.VISION: _handle_vision,
    }

    # --- Learning ---

    _TEACH_PREFIXES = ("remember that ", "learn that ", "remember: ", "learn: ")

    def _teach_fact(self, text: str) -> str | None:
        """Strip teach phrasing ('remember that …', 'learn: …') -> the fact.

        Returns None when the text is a generic learning goal rather than a
        storable fact ("improve NovaControl", "write more tests").
        """
        lower = text.lower().strip()
        for prefix in self._TEACH_PREFIXES:
            if lower.startswith(prefix):
                fact = text[len(prefix):].strip()
                if fact:
                    return fact
        return None

    async def teach_knowledge(self, fact: str, *, source: str = "learn_tab") -> dict[str, Any]:
        """Persist a typed fact as recallable knowledge (KNOWLEDGE namespace).

        This is the Learn tab's real 'learn' path: what the user types becomes
        durable knowledge that chat and memory recall can retrieve later.
        """
        fact = fact.strip()
        if not fact:
            raise ValueError("Nothing to learn: the fact is empty.")
        existing = await self.memory.retrieve(MemoryNamespace.KNOWLEDGE, fact, limit=5)
        for result in existing:
            if result.record.text == fact:
                return {
                    "mode": "knowledge_teach",
                    "message": "I already know this.",
                    "memory": result.record.to_dict(),
                    "duplicate": True,
                }
        key = f"fact-{uuid4().hex[:12]}"
        record = await self.memory.remember(
            MemoryNamespace.KNOWLEDGE, key,
            {"fact": fact, "source": source},
            text=fact,
            importance=0.9,
        )
        self._record_activity("learn", "Knowledge learned", fact[:60])
        return {
            "mode": "knowledge_teach",
            "message": f"Learned: {fact[:80]}{'…' if len(fact) > 80 else ''}",
            "memory": record.to_dict(),
            "duplicate": False,
        }

    async def list_knowledge(self, query: str = "", *, limit: int = 20) -> dict[str, Any]:
        """List taught knowledge, optionally filtered by a search query."""
        results = await self.memory.retrieve(MemoryNamespace.KNOWLEDGE, query, limit=limit)
        facts = [result.record.to_dict() | {"score": result.score} for result in results]
        return {"mode": "knowledge_list", "facts": facts, "count": len(facts)}

    # -- Phase 32: structured personal knowledge -----------------------------

    def _personal_access(self, *, project: str = "", sensitive: bool = False) -> KnowledgeAccess:
        return KnowledgeAccess.user(project=project, allow_sensitive=sensitive)

    async def personal_status(self) -> dict[str, Any]:
        """Structured knowledge counts, categories, privacy and load state."""
        return await self.personal_memory.status()

    async def personal_remember(self, content: str, **fields: Any) -> dict[str, Any]:
        """Acquire one record with its source, kind and provenance stated."""
        result = await self.personal_memory.remember(content, **fields)
        # A detected contradiction is a real, inspectable outcome: refusing it
        # would throw away the incoming record and hide the conflict. Only a
        # malformed/refused write raises here.
        if result.action in {"rejected", "failed"}:
            raise ValueError("; ".join(result.reasons) or "the knowledge record was refused")
        return result.to_dict()

    async def personal_search(
        self,
        query: str = "",
        *,
        project: str = "",
        entity: str = "",
        category: str = "",
        kind: str = "",
        limit: int = 10,
        include_unverified: bool = False,
        include_historical: bool = False,
        include_contradicted: bool = False,
        include_expired: bool = False,
        include_sensitive: bool = False,
        expand_relations: bool = True,
    ) -> dict[str, Any]:
        """Contextual retrieval; the default excludes historical and unverified rows."""
        hits = await self.personal_memory.retrieve(
            query,
            access=self._personal_access(project=project, sensitive=include_sensitive),
            limit=limit,
            project=project,
            entity=entity,
            categories=tuple(
                item.strip() for item in category.split(",") if item.strip()
            ),
            kinds=tuple(item.strip() for item in kind.split(",") if item.strip()),
            include_unverified=include_unverified,
            include_historical=include_historical,
            include_contradicted=include_contradicted,
            include_expired=include_expired,
            expand_relations=expand_relations,
        )
        return {
            "mode": "personal_knowledge_search",
            "query": query,
            "hits": [hit.to_dict() for hit in hits],
            "count": len(hits),
        }

    async def personal_inspect(self, record_id: str) -> dict[str, Any]:
        # Explicit control by id is an owner action; bulk search still requires
        # the include_sensitive opt-in, so sensitive records never appear
        # incidentally.
        return await self.personal_memory.inspect(
            record_id, access=self._personal_access(sensitive=True)
        )

    async def personal_correct(
        self, record_id: str, content: str, *, reason: str = ""
    ) -> dict[str, Any]:
        result = await self.personal_memory.correct(
            record_id,
            content,
            reason=reason,
            access=self._personal_access(sensitive=True),
        )
        if not result.ok:
            raise ValueError("; ".join(result.reasons) or "the correction was refused")
        return result.to_dict()

    async def personal_delete(self, record_id: str, *, reason: str = "") -> dict[str, Any]:
        deleted = await self.personal_memory.delete(
            record_id, reason=reason, access=self._personal_access(sensitive=True)
        )
        return {"deleted": deleted, "record_id": record_id}

    async def personal_export(self, *, include_sensitive: bool = False) -> dict[str, Any]:
        return await self.personal_memory.export(include_sensitive=include_sensitive)

    async def personal_consolidate(self) -> dict[str, Any]:
        return (
            await self.personal_memory.consolidate(access=self._personal_access())
        ).to_dict()

    async def personal_cleanup(self) -> dict[str, Any]:
        return await self.personal_memory.cleanup()

    async def personal_resolve(
        self, record_id: str, *, keep: bool = True, reason: str = ""
    ) -> dict[str, Any]:
        result = await self.personal_memory.resolve_conflict(
            record_id,
            keep=keep,
            reason=reason,
            access=self._personal_access(sensitive=True),
        )
        if not result.ok:
            raise ValueError("; ".join(result.reasons) or "the conflict could not be resolved")
        return result.to_dict()

    async def personal_relate(
        self,
        source_id: str,
        predicate: str,
        *,
        target_id: str = "",
        target_label: str = "",
        target_type: str = "entity",
        confidence: float = 0.6,
    ) -> dict[str, Any]:
        relation = await self.personal_memory.relate(
            source_id,
            predicate,
            target_id=target_id,
            target_label=target_label,
            target_type=target_type,
            confidence=confidence,
            access=self._personal_access(sensitive=True),
        )
        if relation is None:
            raise ValueError("the relation source or target was not found")
        return relation.to_dict()

    # -- Phase 11: local knowledge and project awareness ----------------------

    async def search_knowledge(self, query: str, *, limit: int = 5) -> dict[str, Any]:
        """Ranked, cited local knowledge for a question (nothing is modified)."""
        hits = await self.knowledge_engine.search(query, limit=limit)
        return {
            "mode": "knowledge_search",
            "query": query,
            "hits": [hit.to_dict() for hit in hits],
            "count": len(hits),
            "stats": self.knowledge_engine.stats(),
        }

    async def ingest_knowledge(
        self, path: str, *, project: str = "", force: bool = False
    ) -> dict[str, Any]:
        """Read a file or directory into the local index (re-reading only changes)."""
        report = await self.knowledge_engine.ingest_path(
            path, project=project or None, force=force
        )
        self._record_activity("knowledge", "Knowledge indexed", f"{path}: {report.status.value}")
        return {"mode": "knowledge_ingest", **report.to_dict()}

    def project_context(self, path: str = "") -> dict[str, Any]:
        """The active code project: root, branch, language, recent files, errors, tests.

        Passing a ``path`` also makes that project the ACTIVE one (the engine's
        project-scoped retrieval reads it); calling it with no path just reports
        the active project as it stands.
        """
        context = (
            self.knowledge_engine.set_project(path)
            if path.strip()
            else self.knowledge_engine.project_context()
        )
        return {"mode": "project_context", **context.to_dict()}

    async def knowledge_context(
        self, question: str, *, budget_tokens: int | None = None, active_task: str = ""
    ) -> dict[str, Any]:
        """Project awareness + the few excerpts that fit a token budget.

        This is the phase's worked example made callable: the caller passes
        "fix the authentication issue" and gets the project, its branch, what
        recently changed, what errors are open, what the tests said, and the
        matching excerpts — with the omitted count, so a short answer is never
        mistaken for a complete one.
        """
        context = await self.knowledge_engine.context_for(
            question, budget_tokens=budget_tokens, active_task=active_task
        )
        return {"mode": "knowledge_context", **context.to_dict()}

    async def answer_with_knowledge(
        self,
        question: str,
        *,
        budget_tokens: int | None = None,
        active_task: str = "",
    ) -> dict[str, Any]:
        """Answer a question with the local knowledge block in front of the model.

        This is the phase's pipeline end to end as one call — ingest → chunk →
        index → retrieve → rerank → context → **LLM** — with the context
        retrieved and budgeted here and handed to the brain as its own system
        message (`BrainRequest.knowledge`). When no model is configured the
        scratch brain answers locally and the payload says so through
        `brain_mode`: "the model used the context" is a claim this method will
        not make on the model's behalf.
        """
        context = await self.knowledge_engine.context_for(
            question, budget_tokens=budget_tokens, active_task=active_task
        )
        response = await self.brain.chat(
            BrainRequest(text=question, context=self.status(), knowledge=context.text)
        )
        payload = dict(response.payload)
        return {
            "mode": "knowledge_answer",
            "question": question,
            "answer": response.summary,
            "provider": payload.get("provider", ""),
            "brain_mode": payload.get("brain_mode", ""),
            "model_configured": self.brain.model_configured,
            "citations": [hit.chunk.chunk_id for hit in context.hits],
            "knowledge": context.to_dict(),
        }

    def _test_status_hint(self) -> str:
        """What is known about this project's tests — read, or explicitly not known.

        There is no stored test RESULT in this build, so the honest answer is the
        runner the project actually has (recognised, never guessed) and the fact
        that it has not been run from here. Fabricating a pass/fail would be the
        one thing a context block must never do. When a plan DOES run the suite,
        ``_note_test_run`` records the real outcome and this reports that.
        """
        if self._last_test_run:
            return self._last_test_run
        runner = _test_argv(os.getcwd(), "tests")
        return f"{runner[1]} available; not run from NovaControl this session" if runner else ""

    def _note_test_run(self, label: str, exit_code: int, output: str) -> None:
        """Remember the outcome of the last suite this application ran."""
        verdict = "passed" if exit_code == 0 else f"FAILED (exit {exit_code})"
        tail = _output_tail(output).strip().splitlines()
        summary = tail[-1].strip() if tail else ""
        self._last_test_run = f"{label}: {verdict}" + (f" — {summary[:160]}" if summary else "")

    async def build_code_plan(self, goal: str, *, language: str = "python") -> dict[str, Any]:
        """Plan a coding task with language awareness and a concrete artifact.

        Uses the configured LLM to draft the code artifact when available, and
        always falls back to a deterministic plan (the engine knows language
        conventions: module docstrings, test scaffolds, language-appropriate
        file names) so the Build tab plans real coding work, not a generic
        three-step wrapper.
        """
        goal = goal.strip()
        if not goal:
            raise ValueError("Describe what to build first.")
        language = _CODE_LANGUAGES.get(language.lower().strip(), language.lower().strip() or "python")
        artifact_name = _code_artifact_name(goal, language)

        llm_code = ""
        completion = getattr(self.brain, "completion_provider", None)
        configured = bool(getattr(self.brain, "model_configured", False))
        agent_trace: list[dict[str, str]] = []
        agent_meta: dict[str, Any] = {}
        if completion is not None and configured:
            # Real coding agent: draft → run → read the actual error → fix →
            # re-run, bounded rounds. Code that merely parses isn't enough; the
            # artifact shipped is one that RAN clean (or the honest failure).
            from novacontrol.core.code_agent import run_coding_agent

            try:
                result = await run_coding_agent(goal, language, completion, filename=artifact_name)
                llm_code = result.content
                agent_trace = [s.to_dict() for s in result.steps]
                agent_meta = {
                    "ran_ok": result.ran_ok,
                    "fix_rounds": result.fix_rounds,
                    "final_output": result.final_output,
                    "model": result.model_name,
                    "generated_by": result.generated_by,
                }
            except Exception as exc:  # noqa: BLE001 - fallback plan must survive provider errors
                logger.warning("build_code_plan agent loop failed (%s); using deterministic plan", exc)
                llm_code = ""
                agent_trace = [{"kind": "gave_up", "detail": f"Agent loop failed: {exc}", "output": ""}]

        if llm_code:
            generated_by = str(agent_meta.get("generated_by", "llm"))
            verify = agent_meta.get("ran_ok")
            if verify is True:
                verified = " — verified: ran clean"
            elif verify is False:
                verified = " — ran with issues (see agent trace)"
            else:
                verified = ""
            artifact = {"path": artifact_name, "language": language, "content": llm_code, "generated_by": generated_by}
            summary = (
                f"Agent-drafted a {language} implementation for: {goal[:70]}{'…' if len(goal) > 70 else ''}"
                f"{verified}"
            )
        else:
            # No model wired: still return REAL, runnable starter code — an
            # empty editor made "Plan The Code" feel like nothing gets coded.
            # The hint tells the user exactly how to unlock full LLM drafting.
            steps = _code_plan_steps(goal, language)
            artifact = {
                "path": artifact_name,
                "language": language,
                "content": _scaffold_code(goal, language, artifact_name),
                "generated_by": "scaffold",
            }
            summary = (
                f"Scaffolded a {language} starter for: {goal[:70]}{'…' if len(goal) > 70 else ''}"
                " — connect an LLM (Ollama or a cloud key in Settings) for full auto-drafting"
            )

        steps = _code_plan_steps(goal, language)
        from novacontrol.planning.models import Plan, PlanStep

        plan = Plan(goal=goal, steps=tuple(
            PlanStep(title=title, description=description, id=steps_id(i))
            for i, (title, description) in enumerate(steps)
        ))
        self._record_activity("build", "Code plan", f"{language}: {goal[:50]}")
        return {
            "mode": "code_plan",
            "summary": summary,
            "language": language,
            "plan": plan.to_dict(),
            "artifact": artifact,
            "agent": {"steps": agent_trace, **agent_meta},
        }

    # Workspace root for saved Build artifacts: inside the checkout, gitignored
    # (never touches project code), sibling of the app's data dir.
    BUILD_WORKSPACE_DIRNAME = "build_workspace"

    def save_build_artifact(
        self,
        *,
        filename: str,
        content: str,
        language: str = "python",
        goal: str = "",
    ) -> dict[str, Any]:
        """Write a generated code artifact to the Build workspace on disk.

        This is the missing half of the Build tab: /plan/code can DRAFT code,
        but nothing ever wrote it to disk, so "nothing is getting coded". The
        artifact lands in build_workspace/ (gitignored, sibling of data/) and
        the response carries the absolute path so the UI can show it.
        Filenames are sanitized to a bare name — no paths, no traversal.
        """
        from novacontrol.core.build_workspace import safe_artifact_name

        safe_name = safe_artifact_name(filename, language)
        if not content.strip():
            raise ValueError("Nothing to save — the artifact is empty. Generate code first.")
        workspace = Path.cwd() / self.BUILD_WORKSPACE_DIRNAME
        workspace.mkdir(parents=True, exist_ok=True)
        target = workspace / safe_name
        target.write_text(content, encoding="utf-8")
        self._record_activity("build", "Artifact saved", f"{safe_name} ({language})")
        return {
            "mode": "artifact_saved",
            "path": str(target),
            "filename": safe_name,
            "language": language,
            "bytes": len(content.encode("utf-8")),
            "goal": goal[:120],
        }

    async def build_code_project(
        self, goal: str, *, language: str = "python"
    ) -> dict[str, Any]:
        """Plan AND draft a small multi-file project with the coding agent.

        The agent drafts a file map (2-5 files + entry point), runs the entry
        in the sandbox, feeds real errors back, and fixes until it runs clean
        or the budget is spent. Every file is returned so the UI can show the
        whole project; each file can then be saved to the workspace.
        """
        goal = goal.strip()
        if not goal:
            raise ValueError("Describe what to build first.")
        language = _CODE_LANGUAGES.get(language.lower().strip(), language.lower().strip() or "python")
        completion = getattr(self.brain, "completion_provider", None)
        configured = bool(getattr(self.brain, "model_configured", False))

        project_name = _code_artifact_name(goal, language).rsplit(".", 1)[0]

        result = None
        fallback_reason = ""
        if completion is not None and configured:
            from novacontrol.core.code_agent import run_project_agent

            try:
                result = await run_project_agent(goal, language, completion)
            except Exception as exc:  # noqa: BLE001 - scaffold fallback must survive provider errors
                logger.warning("build_code_project agent loop failed (%s); using deterministic scaffold", exc)
                fallback_reason = f"Agent loop failed: {exc}"

        if result is not None:
            files = result.files
            entry = result.entry
            ran_ok = result.ran_ok
            steps: list[dict[str, str]] = [s.to_dict() for s in result.steps]
            final_output = result.final_output
            fix_rounds = result.fix_rounds
            model_name = result.model_name
            generated_by = "agent"
            summary = (
                f"Agent-drafted a {len(files)}-file {language} project "
                f"(entry {entry})"
                + (" — verified: ran clean" if ran_ok
                   else " — ran with issues (see trace)")
            )
        else:
            # No model wired (or the provider hard-failed): still return a
            # REAL, runnable multi-file starter — an error wall made "Plan The
            # Project" feel like nothing gets coded. The scaffold's entry
            # point actually runs in the sandbox, and the trace records the
            # honest reason full agent drafting wasn't used.
            files, entry = _scaffold_project(goal, language)
            steps = []
            if fallback_reason:
                steps.append({"kind": "gave_up", "detail": fallback_reason, "output": ""})
            ran_ok = False
            final_output = ""
            fix_rounds = 0
            model_name = ""
            generated_by = "scaffold"
            from novacontrol.core.code_agent import runtime_available, run_sandboxed

            if runtime_available(language):
                try:
                    ran_ok, final_output = await run_sandboxed(
                        language,
                        [(f["path"], f["content"]) for f in files],
                        entry,
                    )
                    steps.append({
                        "kind": "run",
                        "detail": "Scaffold verified: entry point executed"
                        if ran_ok else "Scaffold entry point failed (see output)",
                        "output": final_output,
                    })
                except Exception as exc:  # noqa: BLE001 - sandbox failure must not hide the scaffold
                    steps.append({"kind": "gave_up", "detail": f"Sandbox execution failed: {exc}", "output": ""})
            else:
                steps.append({
                    "kind": "skipped",
                    "detail": f"No {language} runtime here — scaffold provided but not executed",
                    "output": "",
                })
            for f in files:
                f["generated_by"] = "scaffold"
            summary = (
                f"Scaffolded a {len(files)}-file {language} project starter (entry {entry})"
                + (" — verified: ran clean" if ran_ok else " — not executed here")
                + " — connect a working LLM (Ollama or a cloud key in Settings) for full auto-drafting"
            )

        self._record_activity("build", "Project drafted", f"{language}: {goal[:50]}")
        return {
            "mode": "code_project",
            "project": project_name,
            "goal": goal,
            "language": language,
            "entry": entry,
            "files": files,
            "ran_ok": ran_ok,
            "steps": steps,
            "final_output": final_output,
            "fix_rounds": fix_rounds,
            "model": model_name,
            "generated_by": generated_by,
            "summary": summary,
        }

    async def run_saved_artifact(self, filename: str) -> dict[str, Any]:
        """Re-execute a saved workspace artifact in the same sandbox.

        The Run button for build_workspace/ files: runs the saved code through
        run_sandboxed (fresh temp cwd, timeout, *nix network isolation) and
        reports the real output — no drafting, no model needed.
        """
        from novacontrol.core.build_workspace import safe_artifact_name
        from novacontrol.core.code_agent import RuntimeUnavailable, run_sandboxed

        safe_name = safe_artifact_name(filename, "python")
        path = Path.cwd() / self.BUILD_WORKSPACE_DIRNAME / safe_name
        if not path.is_file():
            raise ValueError(f"{safe_name} is not in the Build workspace — save it first.")
        language = {
            ".py": "python", ".js": "javascript",
        }.get(path.suffix.lower(), "")
        if not language:
            raise ValueError(
                f"{safe_name} is {path.suffix or 'unknown'} — only Python and "
                "JavaScript artifacts can be executed here."
            )
        code = path.read_text(encoding="utf-8")
        try:
            ran_ok, output = await run_sandboxed(language, [(safe_name, code)], safe_name)
        except RuntimeUnavailable as exc:
            raise ValueError(str(exc)) from exc
        self._record_activity("build", "Artifact run", safe_name)
        return {
            "mode": "artifact_run",
            "filename": safe_name,
            "language": language,
            "ran_ok": ran_ok,
            "output": output,
        }

    def list_workspace_artifacts(self) -> dict[str, Any]:
        """Saved artifacts in the Build workspace, newest first."""
        workspace = Path.cwd() / self.BUILD_WORKSPACE_DIRNAME
        if not workspace.is_dir():
            return {"artifacts": []}
        artifacts = []
        for path in sorted(workspace.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if path.is_file() and not path.name.startswith("."):
                artifacts.append({
                    "filename": path.name,
                    "bytes": path.stat().st_size,
                    "runnable": path.suffix.lower() in {".py", ".js"},
                })
        return {"artifacts": artifacts[:30]}

    async def learning_cycle(self, goal: str, *, feedback: str = "") -> dict[str, Any]:
        plan = self.self_improvement.plan(goal)
        key = f"learning-{len((await self.memory.retrieve(MemoryNamespace.LONG_TERM, 'learning', limit=100)))}"
        record = await self.memory.remember(
            MemoryNamespace.LONG_TERM, key,
            {"goal": goal, "feedback": feedback, "actions": [a.to_dict() for a in plan.actions], "findings": [f.to_dict() for f in plan.findings]},
            text=f"Learning cycle for {goal}. Feedback: {feedback}", importance=0.8,
        )
        self._record_activity("learn", "Learning cycle", goal)
        return {"mode": "local_feedback_learning", "message": "Recorded a learning cycle and produced a safe self-improvement plan.", "memory": record.to_dict(), "plan": plan.to_dict()}

    async def autonomous_learning_loop(self, goal: str, *, iterations: int = 3, feedback: str = "") -> dict[str, Any]:
        bounded_iterations = max(1, min(iterations, 5))
        results: list[dict[str, Any]] = []
        next_feedback = feedback
        for index in range(bounded_iterations):
            cycle = await self.learning_cycle(f"{goal} (iteration {index + 1})", feedback=next_feedback)
            findings = cycle["plan"]["findings"]
            results.append({"iteration": index + 1, "memory_key": cycle["memory"]["key"], "action_count": len(cycle["plan"]["actions"]), "finding_count": len(findings), "top_findings": findings[:3]})
            next_feedback = "Focus next cycle on: " + "; ".join(finding["message"] for finding in findings[:3])
        self._record_activity("learn", "Training run", goal)
        return {"mode": "autonomous_local_learning", "training_scope": "feedback memory, planning heuristics, and verified code-improvement plans", "weight_training": False, "iterations": results, "next_feedback": next_feedback}

    # --- Improvement Workflow ---

    def improvement_workflow(self, goal: str) -> dict[str, Any]:
        plan = self.self_improvement.plan(goal)
        findings = [finding.to_dict() for finding in plan.findings]
        actions = [action.to_dict() for action in plan.actions]
        return {
            "goal": goal, "status": "waiting_for_approval",
            "summary": "I inspected the project and prepared a safe improvement workflow.",
            "approval": {"required": True, "approved": False, "temporary_first": True, "message": "Run a temporary preview first, then approve before code changes are promoted."},
            "completed": [
                {"title": "Understood the request", "detail": "Converted your goal into a self-improvement task."},
                {"title": "Inspected the codebase", "detail": f"{plan.profile.source_files} source files, {plan.profile.test_files} test files, {plan.profile.python_lines} Python lines."},
                {"title": "Prepared safe next actions", "detail": f"{len(actions)} actions prepared with test/health verification."},
            ],
            "current": {"title": "Waiting for approval before editing code", "detail": "NovaControl can plan and verify improvements now; code writes remain approval-gated."},
            "remaining": [{"title": action["title"], "detail": action["description"], "verification": action.get("verification", [])} for action in actions],
            "findings": findings[:5],
            "raw_plan": plan.to_dict(),
        }

    def preview_improvement_workflow(self, goal: str) -> dict[str, Any]:
        workflow = self.improvement_workflow(goal)
        changes = build_auto_code_changes(goal)
        verification = verify_code_changes(changes)
        preview_id = uuid4().hex
        self._improvement_previews[preview_id] = {"goal": goal, "changes": changes, "verification": verification}
        workflow["status"] = "temporary_preview_ready"
        workflow["summary"] = "Temporary code preview is ready. Nothing has been written into the project yet."
        workflow["approval"] = {"required": True, "approved": False, "temporary_first": True, "message": "Review this temporary result. Approve only if it works for you."}
        workflow["preview"] = build_preview_payload(preview_id, changes, verification)
        workflow["completed"].append({"title": "Generated temporary code proposal", "detail": f"{len(changes)} file change(s) prepared and syntax checked without touching source files."})
        workflow["current"] = {"title": "Review the temporary preview", "detail": "Approve And Apply will promote this exact preview into the codebase."}
        return workflow

    async def approve_improvement_workflow(self, goal: str, *, preview_id: str | None = None) -> dict[str, Any]:
        if not preview_id:
            preview_id = self.preview_improvement_workflow(goal)["preview"]["id"]
        preview = self._improvement_previews.get(preview_id)
        if preview is None:
            raise ValueError(f"Improvement preview not found: {preview_id}")
        changes = tuple(preview["changes"])
        verification = dict(preview["verification"])
        workflow = self.improvement_workflow(goal)
        if verification.get("ok"):
            results = await self.self_improvement.apply_changes(changes, approval_gateway=ApprovedApprovalGateway())
        else:
            results = ()
        all_applied = bool(results) and all(result.status.value == "applied" for result in results)
        workflow["status"] = "approved_and_applied" if all_applied else "approval_blocked"
        workflow["summary"] = "Approved preview was applied to the codebase." if all_applied else "Approval was received, but the preview did not pass verification."
        workflow["approval"] = {"required": True, "approved": True, "temporary_first": True, "message": "You approved this workflow after preview."}
        workflow["preview"] = build_preview_payload(preview_id, changes, verification)
        workflow["apply_results"] = [result.to_dict() for result in results]
        workflow["completed"].extend([
            {"title": "Approval recorded", "detail": "User approved promoting the temporary preview into code changes."},
            {"title": "Applied approved code changes" if all_applied else "Skipped code apply", "detail": f"{len(results)} change(s) written to the project." if all_applied else "Fix preview verification errors before applying changes."},
        ])
        workflow["current"] = {"title": "Run verification", "detail": "Run the test suite and health check after approved code changes are written."}
        return workflow

    # --- Desktop / Phone Command Helpers ---

    def _mint_approval(self, command: str, plan: dict[str, Any]) -> str:
        """Mint a server-side approval token bound to an exact planned command."""
        now = time.time()
        for stale_token in [t for t, r in self._pending_approvals.items() if r["expires_at"] <= now]:
            self._pending_approvals.pop(stale_token, None)
        token = uuid4().hex
        self._pending_approvals[token] = {
            "command": command,
            "plan": copy.deepcopy(plan),
            "expires_at": now + self.approval_ttl_seconds,
        }
        return token

    def _approval_family(self, token: str, command: str) -> str:
        """The device family of the plan a pending token approves, without consuming it.

        Raises the same ValueError (HTTP 403) ``_consume_approval`` would for an
        unknown, expired or mismatched token, so a caller can dispatch on the
        stored plan BEFORE any routing decision and a token that cannot execute
        says why instead of the command being re-routed.
        """
        record = self._pending_approvals.get(token)
        if record is None:
            raise ValueError(
                "Approval token is unknown. Plan the command again and approve the freshly previewed action."
            )
        if time.time() > record["expires_at"]:
            self._pending_approvals.pop(token, None)
            raise ValueError("Approval token has expired. Plan the command again and approve it within the time window.")
        if record["command"] != command:
            raise ValueError("Approval token does not match this command. Re-plan and approve the exact command.")
        plan = record.get("plan") or {}
        return str(plan.get("family", "") or "")

    def _consume_approval(self, token: str, command: str) -> dict[str, Any]:
        """Validate and consume a single-use approval token for a specific command."""
        record = self._pending_approvals.get(token)
        if record is None:
            raise ValueError(
                "Approval token is unknown. Plan the command again and approve the freshly previewed action."
            )
        if time.time() > record["expires_at"]:
            self._pending_approvals.pop(token, None)
            raise ValueError("Approval token has expired. Plan the command again and approve it within the time window.")
        if record["command"] != command:
            raise ValueError("Approval token does not match this command. Re-plan and approve the exact command.")
        # Single-use: remove before returning, so the caller may mutate the plan (status, results)
        # without affecting any record. No copy needed — nothing else references the stored plan now.
        self._pending_approvals.pop(token, None)
        return cast(dict[str, Any], record["plan"])

    def _compose_with_nlp_entities(self, command: str, workflow: Any) -> Any:
        """Let the language layer fill a compose step's app, recipient and message.

        The desktop parser reads the phrasing; the NLP entity layer is the one
        place that names an APPLICATION, a CONTACT and a MESSAGE. When it is
        confident about any of them, that reading wins over the parser's guess.
        It can only refine a step that is already a draft — never turn an
        unrelated command into one — and every access is guarded so a language
        reading can never fail planning.
        """
        try:
            understood = self.intelligence.understand(command)
            entities = dict(getattr(understood.intent, "entities", {}) or {})
        except Exception:
            return workflow
        if not entities:
            return workflow
        app = " ".join(dict.fromkeys(str(entities.get("application") or "").split())).strip().lower()
        contact = str(entities.get("contact") or entities.get("recipient") or "").strip()
        message = str(entities.get("message") or "").strip()
        if not (app or contact or message):
            return workflow
        from novacontrol.desktop.models import DesktopAction as _DA
        from novacontrol.desktop.models import DesktopActionType as _DAT
        from novacontrol.desktop.models import DesktopWorkflow as _DW

        actions: list[Any] = []
        changed = False
        for action in workflow.actions:
            if action.type is _DAT.COMPOSE_MESSAGE:
                parameters = dict(action.parameters)
                # Only fill what the parser left empty: the parser sees the
                # chain context, so a value it got from the sentence wins.
                if app and not parameters.get("app"):
                    parameters["app"] = app
                if message and not parameters.get("message"):
                    parameters["message"] = message
                actions.append(
                    _DA(
                        type=action.type,
                        target=action.target or contact,
                        description=(
                            f"Draft a {app} message to '{action.target or contact}' (you press Send)"
                            if app and not dict(action.parameters).get("app")
                            else action.description
                        ),
                        parameters=parameters,
                        id=action.id,
                    )
                )
                changed = True
            else:
                actions.append(action)
        return _DW(name=workflow.name, actions=tuple(actions), id=workflow.id) if changed else workflow

    def plan_desktop_command(self, command: str) -> dict[str, Any]:
        """Parse a JARVIS command into a workflow, mint an approval token, and return the plan.

        The desktop controller owns parsing and per-step planning (plan_command);
        this method only wraps the result in the plan envelope and mints the
        approval token, so a new step kind touches desktop/controller.py only.

        The NATIVE desktop parser plans the whole command first: its chain
        parser keeps cross-clause context ("open steam and go to library and
        launch gta v" knows 'library' and 'gta v' belong to Steam), which the
        GIL's clause-wise split destroys. The GIL clause-merge is the fallback
        for chains the native parser cannot span — e.g. "open notepad and
        take a screenshot", whose clauses belong to different domains. A
        native plan containing a fallback 'execute' step means the parser
        gave up, so the GIL merge takes over.
        """
        from novacontrol.desktop.models import DesktopActionType as _DAT
        from novacontrol.desktop.models import DesktopWorkflow as _DW

        combined, actions_descriptions, first_target = self.desktop.plan_command(command)
        combined = self._compose_with_nlp_entities(command, combined)
        native_failed = any(
            action.type is _DAT.EXECUTE_SCRIPT for action in combined.actions
        )
        if native_failed:
            # GIL clause-merge fallback: plan each clause in order and merge.
            understood = self.intelligence.understand(command)
            clauses = (
                [i.normalized_input for i in understood.intents]
                if understood.strategy == "multi_intent" and understood.intents
                else None
            )
            if clauses:
                merged_actions: list[Any] = []
                descriptions: list[str] = []
                first_target = ""
                for clause in clauses:
                    clause_workflow, clause_descriptions, clause_target = self.desktop.plan_command(clause)
                    merged_actions.extend(clause_workflow.actions)
                    descriptions.extend(clause_descriptions)
                    if not first_target:
                        first_target = clause_target
                combined = _DW(name=command[:40] or "Command", actions=tuple(merged_actions))
                actions_descriptions = descriptions
        # PHASE D SAFETY: an unmatched phrase must be refused, not re-aimed at a
        # shell. The native parser marks "I don't understand" with an
        # EXECUTE_SCRIPT step (which also triggers the GIL fallback above); if,
        # after every fallback, the plan STILL contains no real action, the
        # whole command is unmatched. Running it as a script would turn "turn
        # the volume down" into a shell invocation — gated, but the wrong target.
        real_actions = [
            action for action in combined.actions if action.type is not _DAT.EXECUTE_SCRIPT
        ]
        if not real_actions:
            return {
                "route": "desktop_automation",
                "family": "desktop",
                "status": "not_an_action",
                "command": command,
                "target": first_target or "desktop",
                "steps": [],
                "summary": (
                    "I couldn't map that to a desktop action, so nothing was run. "
                    "Try phrasing it as an action I control, e.g. 'open <app>', "
                    "'close <app>', 'take a screenshot', 'type <text>', 'press enter', "
                    "'click <label>', 'search for <query>', or 'go to <folder>'."
                ),
                "approval": {
                    "required": False, "approved": False,
                    "message": "No desktop action was detected, so there is nothing to approve.",
                },
                "workflow": {"id": "", "name": "No action", "actions": []},
            }
        plan: dict[str, Any] = {
            "route": "desktop_automation",
            "family": "desktop",
            "status": "waiting_for_approval",
            "command": command,
            "target": first_target,
            "steps": actions_descriptions,
            "summary": "Planned: " + " → ".join(actions_descriptions),
            "approval": {"required": True, "approved": False, "message": "Review the actions before running them on your computer."},
            "workflow": combined.to_dict(),
        }
        suggestion = self._continual_plan_suggestion(command, "desktop.command", "desktop")
        if suggestion:
            plan["continual"] = suggestion
        plan["approval"]["token"] = self._mint_approval(command, plan)
        return plan

    async def execute_desktop_command(
        self, command: str, *, approval_token: str | None = None, correlation_id: str = ""
    ) -> dict[str, Any]:
        """Execute a previously planned desktop command, guarded by a server-issued approval token.

        Execution requires a valid, unconsumed token minted by plan_desktop_command for the exact
        command; a missing, unknown, expired, or replayed token raises ValueError (HTTP 403) and
        nothing runs. Use plan_desktop_command to preview before approving.
        ``correlation_id`` (optional) tags the run's progress events so concurrent
        executions interleave cleanly in the UI; blank mints a server-side id.
        """
        if not approval_token:
            raise ValueError(
                "Executing a desktop command requires an approval token. "
                "Call /command/plan first, review the preview, then execute with its token."
            )
        from novacontrol.desktop.models import DesktopAction, DesktopActionType, DesktopWorkflow
        return await self._execute_planned_command(
            command, approval_token,
            controller=self.desktop,
            action_cls=DesktopAction, action_type_cls=DesktopActionType, workflow_cls=DesktopWorkflow,
            result_label="action",
            correlation_id=correlation_id,
        )

    # ── NF-12: game library, launch planning and verified execution ─────
    #
    # These methods are the USER-FACING door to the NF-11 service. They add no
    # discovery of their own: the catalog answers "is it here / is it running",
    # the service answers "did my launch work / may I close it", and this layer
    # only contributes the request shape, the approval token and the envelope
    # the existing command renderer already knows how to draw. Launching keeps
    # the app's existing confirmation rule: a plan first, then the same
    # single-use token, then execution.

    def _game_request_here(self, text: str) -> tuple[str, str]:
        """``(kind, name)`` when this text is a GAME request this host can serve.

        A launch/status phrase is only claimed when the name is one of the
        catalog's candidate titles (or their aliases), so "open calculator" and
        "start the server" keep travelling the desktop plan they always did.
        "attach" needs no name: it is the "the game that is already running"
        request, which the catalog resolves by itself.
        """
        if self.games is None:
            return "", ""
        kind, name = game_request(text)
        if kind == "attach":
            return kind, name
        if name and candidate_title(name) is not None:
            return kind, name
        return "", ""

    def _game_observation_state(self) -> dict[str, Any]:
        """What observation can do right now — never inferred from a launch.

        A verified launch proves a process and a window. Whether those pixels
        can be captured is a different question, answered by the same capability
        row the Readiness card shows.
        """
        try:
            capture = dict(self.novaforge.capabilities().get("capture") or {})
        except Exception:  # noqa: BLE001 - a capability read cannot fail a launch
            capture = {}
        return {
            "available": bool(capture.get("available")),
            "reason": str(capture.get("reason") or ""),
            "implied_by_launch": False,
            "note": (
                "A verified launch is not a verified capture: save a mission and "
                "start a session to learn whether this game's frames can actually be read."
            ),
        }

    async def game_library(self, query: str = "") -> dict[str, Any]:
        """Discovered games (optionally filtered), plus this service's own state.

        One read, one inventory: the rows are the catalog's, the owned claim and
        history are the service's. A host without the service says so instead of
        returning an empty list that would read as "no games installed".
        """
        if self.games is None:
            return {
                "available": False,
                "entries": [],
                "counts": {},
                "query": str(query or "").strip(),
                "matched": 0,
                "total": 0,
                "owned": None,
                "history": [],
                "memory": {"ok": True, "available": False, "reason": "No launch service is wired."},
                "reason": (
                    "No game catalog is wired on this host. Discovery needs the JARVIS "
                    "desktop runner's Steam/shortcut/process seams."
                ),
                "limitations": [],
            }
        body = await self.games.catalog_payload()
        status = await self.games.status_payload()
        wanted = str(query or "").strip()
        rows = body.get("entries", [])
        if wanted:
            rows = [row for row in rows if row_matches(row, wanted)]
        body["available"] = True
        body["query"] = wanted
        body["total"] = len(body.get("entries", []))
        body["entries"] = rows
        body["matched"] = len(rows)
        body["owned"] = status["owned"]
        body["history"] = status["history"]
        body["memory"] = status["memory"]
        body["observation"] = self._game_observation_state()
        return body

    async def game_library_resolve(self, query: str) -> dict[str, Any]:
        """Resolve one name against the catalog WITHOUT launching anything."""
        if self.games is None:
            return {
                "available": False,
                "status": "NOT_TESTED",
                "entry": None,
                "candidates": [],
                "launchable": False,
                "reason": "No game catalog is wired on this host.",
            }
        resolution = await self.games.catalog.resolve(query)
        entry = resolution.get("entry")
        memory = await self.games.memory_check()
        return {
            **resolution,
            "available": True,
            "launchable": bool(
                entry is not None and entry.get("status") == INSTALLED_AND_LAUNCHABLE
            ),
            "memory": memory,
            "observation": self._game_observation_state(),
        }

    async def plan_game_launch(self, text: str) -> dict[str, Any]:
        """Preview EXACTLY what would start, and mint the approval token.

        The plan carries the resolved title, the verified install evidence, the
        target that would be issued and the resource gate's measurement. Nothing
        is launched here; a name that cannot be resolved unambiguously gets a
        plan with NO token, because there is no single action to approve.
        """
        command = str(text or "").strip()
        kind, name = game_request(command)
        if not command:
            raise ValueError("A game name is required.")
        if self.games is None:
            return self._game_envelope(
                command=command,
                status="NOT_TESTED",
                summary=(
                    "No game launch service is wired on this host, so nothing can be "
                    "previewed or started. Discovery needs the JARVIS desktop runner."
                ),
                approval={"required": False, "approved": False, "message": "No launch service."},
            )
        if kind == "attach":
            return await self._game_attach_envelope(command)
        claim = await self.games.owned_claim()
        if claim is not None:
            # One game at a time, and only after the previous test's exit is
            # confirmed. A plan here would mint a token whose execution the
            # service would refuse, so the refusal is reported at the preview.
            return self._game_envelope(
                command=command,
                status="ANOTHER_GAME_OWNED",
                summary=(
                    f"{claim.name} was started by this service (pid {claim.pid}) and has not "
                    "been confirmed closed. Close it before launching another game."
                ),
                entry={"title": claim.name},
                steps=[
                    "Close the tracked instance through its window and confirm it exited.",
                    "Then preview the next launch.",
                ],
            )
        resolution = await self.games.catalog.resolve(name or command)
        status = str(resolution["status"])
        entry = resolution.get("entry")
        memory = await self.games.memory_check()
        if status == AMBIGUOUS_MATCH:
            return self._game_envelope(
                command=command,
                status=AMBIGUOUS_MATCH,
                summary=(
                    "More than one installed title matches that name, so nothing was "
                    "prepared. Name the edition you mean."
                ),
                entry=None,
                candidates=resolution.get("candidates") or [],
                memory=memory,
            )
        if entry is None or status != INSTALLED_AND_LAUNCHABLE:
            reason = (entry or {}).get("reason") or "This title cannot be launched."
            return self._game_envelope(
                command=command,
                status=status,
                summary=reason,
                entry=entry,
                memory=memory,
                attach=await self.games.adopt(name or command)
                if status == ALREADY_RUNNING
                else None,
            )
        if not memory["ok"]:
            return self._game_envelope(
                command=command,
                status="LAUNCH_REFUSED",
                summary=f"Launch refused by the resource gate: {memory['reason']}.",
                entry=entry,
                memory=memory,
            )
        artifact = entry.get("artifact") or {}
        source = str(artifact.get("source") or "unknown")
        target = str(artifact.get("launch_target") or "")
        steps = [
            f"Start {entry['title']!r} through {source} ({target or 'no target recorded'}).",
            "Verify the exact process identity (pid and start time) and that its window appeared.",
            "Send no input: stop at the game's own first screen.",
            "Close only this instance through its window and confirm it exited before anything else starts.",
        ]
        plan = self._game_envelope(
            command=command,
            status="waiting_for_approval",
            summary=(
                f"{entry['title']} is installed and launchable via {source}. "
                "Approving starts exactly this installation and verifies its process and window."
            ),
            entry=entry,
            memory=memory,
            steps=steps,
            workflow={
                "id": "",
                "name": f"Launch {entry['title']}",
                "actions": [
                    {
                        "type": "game_launch",
                        "target": target,
                        "description": f"Launch {entry['title']} via {source}",
                    }
                ],
            },
        )
        token = self._mint_approval(command, plan)
        plan["approval"] = {
            "required": True,
            "approved": False,
            "token": token,
            "message": (
                "Approving starts this verified installation. Nothing is sent to the game "
                "and no other game is closed."
            ),
        }
        return plan

    async def execute_game_launch(
        self, text: str, *, approval_token: str | None = None
    ) -> dict[str, Any]:
        """Run an approved game launch, reporting each verified stage separately.

        A missing, expired or replayed token raises ``ValueError`` (HTTP 403) and
        nothing starts. The result distinguishes the launch being REQUESTED, a
        process STARTING, a WINDOW appearing and the launch being VERIFIED — a
        command that was issued is never reported as a successful start.
        """
        command = str(text or "").strip()
        if not command:
            raise ValueError("A game name is required.")
        if self.games is None:
            raise ValueError("No game launch service is wired on this host.")
        if not approval_token:
            raise ValueError(
                "Launching a game requires an approval token. Preview it first, then "
                "approve the exact plan."
            )
        self._consume_approval(approval_token, command)
        _kind, name = game_request(command)
        learning_started = time.perf_counter()
        try:
            result = await self.games.launch(name or command)
        except RuntimeError as exc:
            # A race the plan could not see: another instance became this
            # service's own between preview and approval. Refusing is a result,
            # not a server error — nothing was started.
            return {
                "route": "game_launch",
                "status": "LAUNCH_REFUSED",
                "command": command,
                "target": name or command,
                "summary": str(exc),
                "approval": {
                    "required": True,
                    "approved": True,
                    "message": "The token was accepted; the launch itself was refused.",
                },
                "execution_results": [
                    {
                        "action": "game_launch",
                        "status": "failed",
                        "error": str(exc),
                        "output": {},
                    }
                ],
                "stages": {
                    "launch_requested": True,
                    "process_started": False,
                    "window_detected": False,
                    "launch_verified": False,
                },
                "game": {"status": "LAUNCH_REFUSED", "reason": str(exc)},
                "observation": self._game_observation_state(),
            }
        launch = result.get("launch") or {}
        verified = bool(launch.get("verified"))
        stages = {
            "launch_requested": True,
            "process_started": bool(launch.get("pid")),
            "window_detected": bool(launch.get("window")),
            "launch_verified": verified,
        }
        reason = str(result.get("reason") or "")
        entry = result.get("entry") or {}
        target = str(entry.get("title") or launch.get("name") or name or command)
        if verified:
            summary = f"{target} started and was verified: {launch.get('verification')}."
        elif stages["process_started"]:
            summary = f"{target} started but the launch is NOT verified: {reason}"
        else:
            summary = f"{target} was not started: {reason}"
        response = {
            "route": "game_launch",
            "status": result.get("status"),
            "command": command,
            "target": target,
            "summary": summary,
            "approval": {
                "required": True,
                "approved": True,
                "message": "Approved and executed once through the single-use token.",
            },
            "execution_results": [
                {
                    "action": "game_launch",
                    "status": "completed" if verified else "failed",
                    "error": "" if verified else reason,
                    "output": result,
                }
            ],
            "stages": stages,
            "game": result,
            "observation": self._game_observation_state(),
        }
        try:
            self._capture_verified_game_launch_learning(
                command=command,
                payload=response,
                elapsed_ms=(time.perf_counter() - learning_started) * 1000.0,
            )
        except Exception:
            pass
        return response

    async def close_game_launch(self, *, launch_id: str = "") -> dict[str, Any]:
        """Close ONLY the instance this process started, and confirm it exited."""
        if self.games is None:
            raise ValueError("No game launch service is wired on this host.")
        outcome = await self.games.close(launch_id=launch_id)
        return {
            **outcome,
            "route": "game_library",
            "summary": str(outcome.get("reason") or ""),
            "observation": self._game_observation_state(),
        }

    async def attach_game(self, query: str = "") -> dict[str, Any]:
        """Report a game that was ALREADY running, without taking ownership."""
        if self.games is None:
            raise ValueError("No game launch service is wired on this host.")
        outcome = await self.games.adopt(str(query or ""))
        return {
            **outcome,
            "route": "game_library",
            "summary": str(outcome.get("reason") or ""),
            "observation": self._game_observation_state(),
        }

    def _game_envelope(
        self,
        *,
        command: str,
        status: str,
        summary: str,
        entry: dict[str, Any] | None = None,
        candidates: list[Any] | None = None,
        memory: dict[str, Any] | None = None,
        steps: list[str] | None = None,
        workflow: dict[str, Any] | None = None,
        attach: dict[str, Any] | None = None,
        approval: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """The plan/result envelope ``renderCommand`` already understands.

        ``workflow.actions`` and ``approval`` are always present so the chat's
        command branch owns this body; a blocked plan carries no token, which is
        what removes the Approve button rather than a renderer special case.
        """
        payload: dict[str, Any] = {
            "route": "game_launch",
            "status": status,
            "command": command,
            "target": (entry or {}).get("title") or "NovaForge library",
            "summary": summary,
            "entry": entry,
            "workflow": workflow or {"id": "", "name": "No launch", "actions": []},
            "approval": approval
            or {
                "required": False,
                "approved": False,
                "message": "Nothing can be launched for this request.",
            },
            "stages": {
                "launch_requested": False,
                "process_started": False,
                "window_detected": False,
                "launch_verified": False,
            },
            "observation": self._game_observation_state(),
        }
        if candidates:
            payload["candidates"] = candidates
        if memory is not None:
            payload["memory"] = memory
        if steps:
            payload["steps"] = steps
        if attach is not None:
            payload["attach"] = attach
        return payload

    async def _game_attach_envelope(self, command: str) -> dict[str, Any]:
        if self.games is None:
            return self._game_envelope(
                command=command,
                status=NOT_FOUND_ON_INTERNAL_STORAGE,
                summary="No game launch service is wired on this host.",
            )
        attached = await self.games.adopt("")
        return self._game_envelope(
            command=command,
            status=str(attached.get("status") or NOT_FOUND_ON_INTERNAL_STORAGE),
            summary=str(attached.get("reason") or ""),
            entry=attached.get("entry"),
            candidates=attached.get("candidates") or [],
            attach=attached,
        )

    async def _handle_game_request(
        self, request: BrainRequest, text: str
    ) -> tuple[str, dict[str, Any]]:
        """Chat entry point for the two game questions a person actually asks.

        A status question is answered from the catalog row (installed / running /
        missing / needs a runtime). A launch question returns a PLAN, never a
        launch: the same approval the command panel uses gates it, because chat
        is a place to ask, not a way around the gate.
        """
        kind, name = game_request(text)
        if kind == "attach":
            return "game_library", await self.attach_game("")
        if kind == "status":
            resolution = await self.game_library_resolve(name)
            entry = resolution.get("entry") or {}
            title = str(entry.get("title") or name)
            status = str(resolution.get("status") or "")
            reason = str(entry.get("reason") or resolution.get("reason") or "")
            return "game_library", {
                **resolution,
                "summary": f"{title}: {status.replace('_', ' ').lower()}. {reason}".strip(),
            }
        return "game_launch", await self.plan_game_launch(text)

    def plan_browser_command(self, command: str) -> dict[str, Any]:
        """Parse a browser command into a workflow, mint an approval token, and return the plan."""
        from novacontrol.browser.models import BrowserWorkflow

        parsed_actions = parse_browser_command(command)
        browser_actions: list[Any] = []
        action_descriptions: list[str] = []
        for step in parsed_actions:
            if step["action"] == "navigate":
                wf = self.browser.plan_navigation(step["target"])
                browser_actions.extend(wf.actions)
                action_descriptions.append(f"Navigate to {step['target']}")
            elif step["action"] == "fill_form":
                fields = dict(step.get("fields") or {})
                wf = self.browser.plan_form_fill(step["target"], fields)
                browser_actions.extend(wf.actions)
                field_note = f" ({len(fields)} field(s))" if fields else ""
                action_descriptions.append(f"Fill form at {step['target']}{field_note}")
            elif step["action"] == "search":
                # The parser already resolved the query into a search-engine URL.
                wf = self.browser.plan_navigation(step["target"])
                browser_actions.extend(wf.actions)
                # Follow the navigation with an extract step so execution
                # RETURNS the top results (an answer), not just a page load.
                extract_wf = self.browser.plan_search_results(limit=6)
                browser_actions.extend(extract_wf.actions)
                query = step.get("query") or step["target"]
                action_descriptions.append(
                    f"Search the web for {query} and read the top results"
                )
        if not browser_actions:
            return {
                "route": "browser_automation",
                "status": "not_an_action",
                "command": command,
                "target": "browser",
                "summary": "I couldn't plan a browser action from that. Try 'navigate to example.com', 'search the web for something', or 'fill the form at https://example.com/login with username=admin'.",
                "approval": {"required": False, "approved": False, "message": "No browser navigation or form-fill action was detected."},
                "workflow": {"id": "", "name": "No action", "actions": []},
            }
        combined = BrowserWorkflow(name=command[:60], actions=tuple(browser_actions))
        plan: dict[str, Any] = {
            "route": "browser_automation",
            "family": "browser",
            "status": "waiting_for_approval",
            "command": command,
            "target": parsed_actions[0]["target"],
            "steps": action_descriptions,
            "summary": "Planned: " + " → ".join(action_descriptions),
            "approval": {"required": True, "approved": False, "message": "Review the browser actions before running them."},
            "workflow": combined.to_dict(),
        }
        suggestion = self._continual_plan_suggestion(command, "browser.command", "browser")
        if suggestion:
            plan["continual"] = suggestion
        plan["approval"]["token"] = self._mint_approval(command, plan)
        return plan

    async def execute_browser_command(
        self, command: str, *, approval_token: str | None = None, correlation_id: str = ""
    ) -> dict[str, Any]:
        """Execute a previously planned browser command, guarded by a server-issued approval token.

        Browser actions (navigate, fill forms) require a valid, unconsumed token minted by
        plan_browser_command for the exact command; a missing, unknown, expired, or replayed token
        raises ValueError (HTTP 403) and nothing runs. Use plan_browser_command to preview first.
        ``correlation_id`` (optional) tags the run's progress events.
        """
        if not approval_token:
            raise ValueError(
                "Executing a browser action requires an approval token. "
                "Call /command/plan first, review the preview, then execute with its token."
            )
        from novacontrol.browser.models import BrowserAction, BrowserActionType, BrowserWorkflow
        return await self._execute_planned_command(
            command, approval_token,
            controller=self.browser,
            action_cls=BrowserAction, action_type_cls=BrowserActionType, workflow_cls=BrowserWorkflow,
            result_label="browser action",
            correlation_id=correlation_id,
        )

    async def _execute_planned_command(
        self,
        command: str,
        approval_token: str,
        *,
        controller: Any,
        action_cls: Any,
        action_type_cls: Any,
        workflow_cls: Any,
        result_label: str,
        correlation_id: str = "",
    ) -> dict[str, Any]:
        """Consume a valid token, rebuild the stored plan, and run it through a controller.

        Shared by desktop and browser execution: both validate the same token, rebuild the
        serialized workflow via _workflow_from_plan, execute under auto-approval (a server-minted
        token was already validated), then mark the plan executed.
        """
        learning_started = time.perf_counter()
        plan = self._consume_approval(approval_token, command)
        # The token's plan records which device family minted it. The caller
        # dispatches by brain intent, but the inline Approve button posts
        # /command/execute for plans minted by ANY /plan endpoint — so the
        # stored family wins when it disagrees with the intent dispatch, or a
        # desktop execute_script plan would be rebuilt as a browser action and
        # crash ('execute_script' is not a valid BrowserActionType).
        family = str(plan.get("family", "") or "")
        family_classes = _workflow_classes_for_family(family)
        if family_classes is not None:
            action_cls, action_type_cls, workflow_cls = family_classes
        workflow = _workflow_from_plan(
            plan["workflow"],
            action_cls=action_cls, action_type_cls=action_type_cls, workflow_cls=workflow_cls,
        )

        # Announce each action on the app bus as it starts, so the single
        # activity channel shows live command progress while actions run. Every
        # announcement of ONE execution shares a run-scoped correlation_id so a
        # UI can interleave two concurrent executions of the same family
        # (two Approve And Runs in two tabs) without mixing their rows.
        correlation_id = correlation_id.strip() or uuid4().hex

        async def announce(detail: str) -> None:
            await self.event_bus.publish(
                Event(
                    type="command.progress",
                    payload={"step": "executing", "detail": detail, "correlation_id": correlation_id, "command": command},
                    source="command",
                )
            )

        # Execute with auto-approval (a server-minted token was validated above)
        controller.approval_gateway = ApprovedApprovalGateway()
        try:
            results = await controller.execute_workflow(workflow, progress=announce)
        finally:
            controller.approval_gateway = DenyByDefaultApprovalGateway()
        plan["status"] = "executed"
        plan["approval"]["approved"] = True
        plan["execution_results"] = [r.to_dict() for r in results]
        succeeded = sum(1 for r in results if r.status.value == "completed")
        plan["summary"] = f"Executed {succeeded}/{len(results)} {result_label}(s) successfully."
        # A search workflow carries an extract step AFTER its navigation; when
        # it ran, turn its results into the answer the user actually asked
        # for (top titles + links), not just a successful page load.
        if command.strip().lower().startswith(("search the web", "google ", "look up ", "web search")):
            answer = _summarize_search_results(plan["execution_results"])
            if answer:
                plan["summary"] = answer
                plan["search_answer"] = answer
        if succeeded:
            self._record_activity("command", "Command executed", command)
        # Phase 27: the workflow has ALREADY executed. Record what it actually
        # did (and did not verify) without letting a learning defect surface to
        # the caller that approved it.
        try:
            self._capture_execution_learning(
                command=command,
                device=str(plan.get("family", "") or "desktop"),
                payload=plan,
                elapsed_ms=(time.perf_counter() - learning_started) * 1000.0,
                correlation=correlation_id,
            )
        except Exception:
            pass
        return plan

    def _record_activity(self, type_: str, title: str, detail: str = "") -> None:
        """Record one completed action in the recent-activity journal AND
        announce it on the bus as ``<type>.completed`` so every open UI tab
        appends it to the Recent Activity timeline over the shared SSE channel
        — including actions that started from another client (CLI, GUI, a
        second tab). Journal is in-memory (bounded); the SSE frame carries the
        same {type, title, detail, at} shape as /activity returns."""
        self.activity.record(type_, title, detail)
        entry = self.activity.recent(limit=1)
        payload = dict(entry[0]) if entry else {"type": type_, "title": title, "detail": detail}
        self._bus_schedule(
            Event(type=f"{type_}.completed", payload=payload, source="activity")
        )

    def _bus_schedule(self, event: Event) -> None:
        """Publish on the app bus, tolerating a closed/absent loop (journal
        recording must never fail the completed action it reports)."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        loop.create_task(self.event_bus.publish(event))

    def plan_phone_command(self, command: str) -> dict[str, Any]:
        """Plan a phone workflow for open/text/call/screenshot phrasing.

        parse_phone_command classifies the phrasing; each kind maps to one
        controller planner so the workflow carries the right PhoneActionType.
        """
        kind, argument = parse_phone_command(command)
        if kind == "text":
            workflow = self.phone.plan_send_text(argument)
            summary = "Prepared a text message for your phone."
            target = workflow.actions[0].target or "messaging"
        elif kind == "call":
            contact = argument.replace("call ", "", 1).replace("dial ", "", 1).strip() or "contact"
            workflow = self.phone.plan_call(contact)
            summary = f"Prepared a call to {contact} on your phone."
            target = contact
        elif kind == "screenshot":
            workflow = self.phone.plan_screenshot()
            summary = "Prepared a screenshot capture on your phone."
            target = "screen"
        elif kind == "search":
            workflow = self.phone.plan_search(argument)
            query, provider = workflow.actions[0].parameters["query"], workflow.actions[0].parameters["provider"]
            summary = f"Prepared a {provider} search for {query!r} on your phone."
            target = provider
        elif kind == "open_files":
            workflow = self.phone.plan_open_file(argument)
            summary = f"Prepared to open {argument!r} on your phone."
            target = workflow.actions[0].target
        else:
            workflow = self.phone.plan_open_application(argument)
            summary = f"Prepared a phone action for {argument}."
            target = argument
        status = self.phone.status()
        plan: dict[str, Any] = {
            "route": "phone_control",
            "family": "phone",
            "status": "waiting_for_approval" if status.available else "waiting_for_phone_bridge",
            "command": command,
            "target": target,
            "summary": summary,
            "approval": {
                "required": True,
                "approved": False,
                "message": "Pair and review the phone action before running it.",
            },
            "bridge": status.to_dict(),
            "workflow": workflow.to_dict(),
        }
        suggestion = self._continual_plan_suggestion(command, "phone.command", "phone")
        if suggestion:
            plan["continual"] = suggestion
        if status.available:
            # A paired device can really be driven, so execution must be approval-gated
            # like desktop/browser: mint a token only the server can validate.
            plan["approval"]["token"] = self._mint_approval(command, plan)
        return plan

    async def execute_phone_command(
        self, command: str, *, approval_token: str | None = None, correlation_id: str = ""
    ) -> dict[str, Any]:
        """Run a planned phone action, guarded by a server-issued approval token.

        While no bridge/device is available, phone execution is not real: return the
        pairing plan so the UI guides the user to pair a device (nothing runs and no
        token is required). Once a device is available, execution requires a valid,
        unconsumed token minted by plan_phone_command for the exact command; a
        missing, unknown, expired, or replayed token raises ValueError (HTTP 403).
        """
        if not self.phone.status().available:
            return self.plan_phone_command(command)
        if not approval_token:
            raise ValueError(
                "Executing a phone action requires an approval token. "
                "Call /phone/plan first, review the preview, then execute with its token."
            )
        from novacontrol.phone.models import PhoneAction, PhoneActionType, PhoneWorkflow
        return await self._execute_planned_command(
            command, approval_token,
            controller=self.phone,
            action_cls=PhoneAction, action_type_cls=PhoneActionType, workflow_cls=PhoneWorkflow,
            result_label="phone action",
            correlation_id=correlation_id,
        )

    _PHONE_INTENTS = frozenset({
        IntentName.PHONE_OPEN_APP, IntentName.PHONE_SEND_TEXT, IntentName.PHONE_CALL,
        IntentName.PHONE_SCREENSHOT, IntentName.PHONE_CONNECT, IntentName.PHONE_STATUS,
    })
    _BROWSER_INTENTS = frozenset({
        IntentName.NAVIGATE, IntentName.SEARCH_WEB, IntentName.EXTRACT_PAGE, IntentName.FILL_FORM,
    })
    _DESKTOP_INTENTS = frozenset({
        IntentName.OPEN_APPLICATION, IntentName.CLOSE_APPLICATION, IntentName.OPEN_FOLDER,
        IntentName.TAKE_SCREENSHOT, IntentName.TYPE_TEXT, IntentName.PRESS_KEY,
    })

    def _dispatch_device_command(self, command: str) -> dict[str, Any]:
        """Route a device command to the appropriate plan function.

        The Global Intelligence Layer decides first (normalization, typo
        tolerance, references, multi-intent decomposition); the legacy brain
        is the fallback for anything it leaves unresolved.
        """
        understood = self.intelligence.understand(command)
        intent = understood.intent.intent if understood.strategy != "clarification" else None
        if intent in self._PHONE_INTENTS:
            return self.plan_phone_command(command)
        if intent in self._BROWSER_INTENTS:
            return self.plan_browser_command(command)
        if intent in self._DESKTOP_INTENTS:
            return self.plan_desktop_command(command)
        decision = self.brain.decide(BrainRequest(text=command, context=self.status()))
        if decision.intent is BrainIntent.PHONE_CONTROL:
            return self.plan_phone_command(command)
        if decision.intent is BrainIntent.DESKTOP_AUTOMATION:
            return self.plan_desktop_command(command)
        if decision.intent is BrainIntent.BROWSER_AUTOMATION:
            return self.plan_browser_command(command)
        return {
            "route": decision.intent.value, "status": "not_an_action",
            "command": command, "target": "NovaControl",
            "summary": "This command is not a direct device action. Use Chat or Explore for this request.",
            "approval": {"required": False, "approved": False, "message": "No desktop, phone, or browser action was detected."},
            "workflow": {"id": "", "name": "No action", "actions": []},
        }

    def plan_command(self, command: str) -> dict[str, Any]:
        return self._dispatch_device_command(command)

    async def plan_command_or_game(self, command: str) -> dict[str, Any]:
        """The unified planning door: a catalog game first, then the devices.

        ``/command/plan`` serves both the Quick Command tab and the Approve And
        Run button, so routing a game phrase here keeps ONE approval surface:
        the plan it returns is executed by ``/command/execute``'s game branch.
        """
        kind, _name = self._game_request_here(command)
        if kind:
            return await self.plan_game_launch(command)
        return self.plan_command(command)

    async def execute_command(
        self, command: str, *, approval_token: str | None = None, correlation_id: str = ""
    ) -> dict[str, Any]:
        """Execute a previously planned command, guarded by a server-issued approval token.

        ``correlation_id`` (optional) tags the run's progress events so two
        concurrent executions of the same family interleave cleanly in the UI.
        """
        # NF-12: an approved GAME launch is executed by the launch service (which
        # verifies the process and window) instead of the generic desktop chain.
        # Chat, the Quick Command tab and the library panel all approve through
        # this one endpoint, so the token gate and the verified path stay shared.
        game_kind, _game_name = self._game_request_here(command)
        if game_kind == "attach":
            return await self.attach_game("")
        if game_kind == "launch":
            return await self.execute_game_launch(command, approval_token=approval_token)
        # A token names the plan it approves, and that plan names its device
        # family. Routing a TOKENED execute by brain intent re-dispatched the
        # phrased command instead: an approved desktop discovery whose phrase the
        # router read differently from the /desktop/plan parser came back as
        # "not_an_action" without ever running - a valid approval silently
        # discarded and reported as "nothing detected". The stored plan wins.
        if approval_token:
            family = self._approval_family(approval_token, command)
            if family == "desktop":
                return await self.execute_desktop_command(
                    command, approval_token=approval_token, correlation_id=correlation_id
                )
            if family == "browser":
                return await self.execute_browser_command(
                    command, approval_token=approval_token, correlation_id=correlation_id
                )
            if family == "phone":
                return await self.execute_phone_command(
                    command, approval_token=approval_token, correlation_id=correlation_id
                )
        decision = self.brain.decide(BrainRequest(text=command, context=self.status()))
        if decision.intent is BrainIntent.DESKTOP_AUTOMATION:
            return await self.execute_desktop_command(command, approval_token=approval_token, correlation_id=correlation_id)
        if decision.intent is BrainIntent.BROWSER_AUTOMATION:
            return await self.execute_browser_command(command, approval_token=approval_token, correlation_id=correlation_id)
        if decision.intent is BrainIntent.PHONE_CONTROL:
            return await self.execute_phone_command(command, approval_token=approval_token, correlation_id=correlation_id)
        return self._dispatch_device_command(command)

    # --- Status ---

    def status(self) -> dict[str, Any]:
        return {
            "runtime_started": self.runtime.state.started,
            "modules": self.runtime.module_names(),
            "skills": [skill.schema.name for skill in self.skills.list()],
            "tools": self.tools_status(),
            # Phase 7: which models this build knows, what each one can do and
            # where that claim came from, the lifecycle policy in force, and how
            # many selections and loads have gone each way.
            "models": self.models_status(),
            # Phase 34: the operational control plane. This is a cached health
            # snapshot and stored incident/config state; polling status never
            # runs a probe. The explicit health/diagnostics controls do that.
            "self_management": self.self_management_status(),
            # Phase 35: counts and limits only. Evidence and reports stay on
            # their own authenticated routes; the status poll never runs
            # research or an assessment.
            "business_opportunities": self.business_opportunities.status(),
            "product_pipeline": self.product_pipeline.status(),
            "customer_growth": self.customer_growth.status(),
            "business_finance": self.business_finance.status(),
            "portfolio_manager": self.portfolio_manager.status(),
            "scheduled_tasks": len(self.scheduler.tasks()),
            "tracked_tasks": len(self.tasks.list()),
            # Trimmed views (no `result` blobs — a completed /ask embeds whole
            # reports) so the System panel can list tasks with delete buttons
            # without inflating every BrainRequest context.
            "tasks": [
                {
                    "id": task.id,
                    "title": task.title,
                    "kind": task.kind,
                    "status": task.status.value,
                    "created_at": task.created_at.isoformat(),
                }
                for task in self.tasks.list()[-40:]
            ],
            "projects": len(self.projects.list_projects()),
            "automation_workflows": len(self.automation.list_workflows()),
            # Phase 30: the persistent board — objective/task counts, the tick
            # posture and the last monitoring conclusions. Read from the
            # service's own records; nothing here probes a model or a disk.
            "persistent_operations": self.operations.status(),
            # Phase 31: what the skill library holds, with evidence-derived
            # reliability. Read from the service's own records; this probes no
            # model, disk or network.
            "skill_library": self.skill_service.status(),
            # Phase 32: the structured personal knowledge model. Counts come
            # from the loaded index; no content is exposed on the status poll.
            "personal_knowledge": self.personal_memory.snapshot(),
            "desktop_available": True,
            "browser_available": True,
            "desktop_runner": type(self.desktop.runner).__name__,
            "browser_runner": type(self.browser.runner).__name__,
            "browser_adapter_available": PlaywrightBrowserRunner.is_available(),
            "self_improvement_available": True,
            "brain": self.brain_status(),
            # What the vision pipeline would do right now: which reader would
            # answer, which model (if any) would be consulted, and whether the
            # cheap OCR path is tried first.
            "vision_pipeline": dict(self.vision_manager.status()),
            # Phase 21: what the perception layer is wired to right now — the
            # capability table with live availability, the budgets in force, and
            # the identity of the last scene. No frame, no text, no pixels.
            "perception_pipeline": dict(self.perception.status()),
            # Phase 22: what the world model holds and can do — versions,
            # entities, transitions, retention and the honest prediction posture.
            # Read from objects the engine already owns, so this costs nothing on
            # a polled path and never probes a model or a disk.
            "world_model": dict(self.world.status()),
            # Phase 23: what interactive learning can do on this machine — the
            # environments and their live capabilities, the policy and ceilings in
            # force, the learned rules, and the honest provider posture. Read from
            # the manager's own records; nothing here probes a model or a disk.
            "interactive_learning": self.learning_status(),
            # Phase 24: what goal-level planning can do on this machine — the
            # goals this session holds, how many were planned and how many runs
            # verified, and the honest provider posture (normally "no world model
            # means every fact is an assertion"). Read from the manager's own
            # records; nothing here probes a model or a disk.
            "goal_planning": self.goal_planning_status(),
            # Phase 25: what embodied sessions can do on this machine — the
            # allowlisted environments and their live availability, the session
            # counts, the ceilings in force, the input door's scope and the honest
            # posture (a real game/window adapter is NOT shipped). Read from the
            # manager's own records; nothing here probes a device or a disk.
            "embodied": self.embodied_status(),
            # Phase 26: what this build can and cannot measure about its own
            # generalization — the corpus and its split counts, the families,
            # the bounded search ceilings, the leak verdict and the capability
            # table with its honest states. Read from the manager's own records;
            # nothing here probes a model or invents a score.
            "generalization": self.generalization_status(),
            # Phase 27: what this build has learned from executed evidence —
            # counts by outcome and kind, active strategy versions with measured
            # performance, open proposals, and the boundaries it never crosses.
            "continual_learning": self.continual_status(),
            # Phase 28: what coordination can do right now — the policy, the
            # registered roles, the task counts and the honest boundaries.
            "collaboration": self.collaboration_status(),
            # Phase 29: the computer operator's live supervisor state, the
            # redacted history counts and the honest device/loop posture. Full
            # device probing is the async `/computer/status` route.
            "computer": self.computer.status(),
            "phone_bridge": self.phone.status().to_dict(),
            "settings": self.settings.to_dict(),
            # Global Intelligence Layer: interpretation health + the capability
            # table the orchestrator plans from (self-improvement feed).
            "intelligence": {
                "telemetry": self.intelligence.telemetry.to_dict(),
                "findings": self.intelligence.telemetry.improvement_findings(),
                "capabilities": self.intelligence.capabilities.to_dict(),
                # The live routing policy, so "why did that go to the model?" is
                # answerable from the running system rather than from the source.
                "thresholds": self.intelligence.thresholds.to_dict(),
                "lexical_exemplars": self.intelligence.lexical.size,
                # Which decision provider decides, and which one answers when it
                # declines — a configured provider that silently stopped being
                # used is visible here rather than inferred from behaviour.
                "decision": self.decision.status(),
            },
        }


# --- Coding-plan helpers (Build tab) -----------------------------------------

logger = logging.getLogger(__name__)

_CODE_LANGUAGES: dict[str, str] = {
    "py": "python", "python": "python",
    "js": "javascript", "javascript": "javascript", "node": "javascript",
    "ts": "typescript", "typescript": "typescript",
    "java": "java", "c": "c", "cpp": "cpp", "c++": "cpp", "c#": "csharp", "cs": "csharp",
    "go": "go", "golang": "go", "rust": "rust", "rs": "rust",
    "rb": "ruby", "ruby": "ruby", "php": "php", "swift": "swift", "kotlin": "kotlin",
    "sh": "shell", "bash": "shell", "shell": "shell", "sql": "sql", "html": "html", "css": "css",
}

_CODE_EXT: dict[str, str] = {
    "python": "py", "javascript": "js", "typescript": "ts", "java": "java",
    "c": "c", "cpp": "cpp", "csharp": "cs", "go": "go", "rust": "rs",
    "ruby": "rb", "php": "php", "swift": "swift", "kotlin": "kt",
    "shell": "sh", "sql": "sql", "html": "html", "css": "css",
}

_CODE_TEST_NAMES: dict[str, str] = {
    "python": "test_{name}.py",
    "javascript": "{name}.test.js",
    "typescript": "{name}.test.ts",
    "java": "{name}Test.java",
    "go": "{name}_test.go",
    "rust": "{name}.rs",  # tests live in the same file behind #[cfg(test)]
    "ruby": "{name}_spec.rb",
    "shell": "test_{name}.sh",
}


def _code_artifact_name(goal: str, language: str) -> str:
    """Derive a kebab/snake artifact file name from the goal words."""
    words = [w for w in re.findall(r"[a-zA-Z0-9]+", goal.lower()) if w not in {
        "a", "an", "the", "write", "create", "build", "make", "implement", "code",
        "program", "function", "class", "script", "in", "for", "that", "with", "to",
        "of", "and", "me", "my", "please", "can", "you",
    }][:4]
    stem = "_".join(words) or "artifact"
    return f"{stem}.{_CODE_EXT.get(language, 'txt')}"


def _scaffold_code(goal: str, language: str, artifact_name: str) -> str:
    """Language-appropriate, RUNNABLE starter code for the typed goal.

    Deterministic by design (no model needed): a correct docstringed entry
    point, a working example implementation for the common "function/util"
    shape, and a main guard. The user edits from something that already runs —
    not from an empty file. Falls back to a commented header for languages
    without a dedicated template.
    """
    title = goal.strip().rstrip(".") or "the task"
    func = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:40] or "solution"
    if func[0].isdigit():
        func = f"task_{func}"
    templates: dict[str, str] = {
        "python": (
            f'"""{title}.\n\nGenerated by NovaControl Build — edit freely, then Save to disk.\n"""\n\n'
            f"\ndef {func}(text: str = '') -> str:\n"
            f'    """Solve: {title}.\n\n'
            '    Replace this body with the real implementation; the shape\n'
            '    below already runs and is trivially testable.\n'
            '    """\n'
            '    if not text:\n'
            '        return ""\n'
            '    return text.strip()\n\n\n'
            'def _self_check() -> None:\n'
            '    """Quick smoke check: `python ' + artifact_name + '` runs it."""\n'
            f'    assert {func}("  hi ") == "hi"\n'
            '    print("self-check passed")\n\n\n'
            'if __name__ == "__main__":\n'
            '    _self_check()\n'
        ),
        "javascript": (
            f"/**\n * {title}.\n * Generated by NovaControl Build — edit freely, then Save to disk.\n */\n\n"
            f"export function {func}(input) {{\n"
            '  if (input == null) return "";\n'
            '  return String(input).trim();\n'
            '}\n\n'
            'if (import.meta.url === `file://${process.argv[1]}`) {\n'
            '  console.log("self-check", {func}("  hi ") === "hi");\n'
            '}\n'
        ),
    }
    if language in templates:
        return templates[language]
    return (
        f"// {title}\n"
        f"// Generated by NovaControl Build — edit freely, then Save to disk.\n\n"
        f"// TODO: implement {func}\n"
    )


def _scaffold_project(goal: str, language: str) -> tuple[list[dict[str, str]], str]:
    """Deterministic multi-file starter for the typed goal (no model needed).

    Project-scope sibling of _scaffold_code: a small, honest file map whose
    entry point actually runs. Python gets main.py + a logic module + a real
    pytest file; JavaScript gets main.js + a logic module + package.json with
    "type": "module" so the ESM import executes under plain `node` in the
    sandbox. Other languages get a structured two-file header split. Every
    file's content is runnable-or-honest — nothing decorative that lies.
    """
    title = goal.strip().rstrip(".") or "the task"
    func = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:40] or "solution"
    if func[0].isdigit():
        func = f"task_{func}"
    stem = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:32] or "project"

    def files_map(pairs: list[tuple[str, str]]) -> list[dict[str, str]]:
        return [{"path": path, "content": content} for path, content in pairs]

    if language == "python":
        # The logic module's import name must be a valid identifier; fall
        # back to a plain name when the goal-derived stem is not.
        module = f"{stem}_logic"
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", module):
            module = "logic"
        logic_file = f"{module}.py"
        files = files_map([
            (
                "main.py",
                f'"""{title} — entry point.\n\n'
                'Generated by NovaControl Build (project scaffold) — edit freely,\n'
                'then save each file to disk from the Build tab.\n"""\n\n'
                f"from {module} import {func}\n\n\n"
                "def main() -> None:\n"
                f'    demo = {func}("  NovaControl ")\n'
                f'    print("{func} demo ->", repr(demo))\n\n\n'
                'if __name__ == "__main__":\n'
                "    main()\n",
            ),
            (
                logic_file,
                f'"""{title} — core module.\n\n'
                'Generated by NovaControl Build — edit freely.\n"""\n\n\n'
                f"def {func}(text: str = '') -> str:\n"
                f'    """Solve: {title}.\n\n'
                '    Replace this body with the real implementation; the shape\n'
                '    below already runs and is trivially testable.\n'
                '    """\n'
                '    if not text:\n'
                '        return ""\n'
                '    return text.strip()\n',
            ),
            (
                f"test_{stem}.py",
                f'"""Tests for: {title}.\"""\n\n'
                f"from {module} import {func}\n\n\n"
                f"def test_{func}_trims_input() -> None:\n"
                f'    assert {func}("  hi ") == "hi"\n\n\n'
                f"def test_{func}_empty_input() -> None:\n"
                f'    assert {func}("") == ""\n',
            ),
        ])
        return files, "main.py"

    if language == "javascript":
        logic_file = f"{stem}_logic.js"
        files = files_map([
            (
                "main.js",
                f"/**\n * {title} — entry point.\n"
                " * Generated by NovaControl Build (project scaffold) — edit freely.\n */\n\n"
                f'import {{ {func} }} from "./{logic_file}";\n\n'
                f'console.log("{func} demo ->", {func}("  NovaControl "));\n',
            ),
            (
                logic_file,
                f"/**\n * {title} — core module.\n"
                " * Generated by NovaControl Build — edit freely.\n */\n\n"
                f"export function {func}(input) {{\n"
                '  if (input == null) return "";\n'
                "  return String(input).trim();\n"
                "}\n",
            ),
            (
                "package.json",
                '{\n'
                f'  "name": "{stem}",\n'
                '  "type": "module",\n'
                '  "private": true\n'
                '}\n',
            ),
        ])
        return files, "main.js"

    ext = _CODE_EXT.get(language, "txt")
    header = (
        f"// {title} — {{role}}\n"
        "// Generated by NovaControl Build (project scaffold) — edit freely.\n\n"
        "// TODO: implement\n"
    )
    files = files_map([
        (f"main.{ext}", header.format(role="entry point")),
        (f"{stem}_logic.{ext}", header.format(role="core module")),
    ])
    return files, f"main.{ext}"


def _code_plan_steps(goal: str, language: str) -> list[tuple[str, str]]:
    """Language-aware coding plan steps (deterministic, no fake data)."""
    test_name = _CODE_TEST_NAMES.get(language, "test_{name}").format(
        name=re.sub(r"\.[a-z]+$", "", _code_artifact_name(goal, language))
    )
    return [
        ("Clarify requirements", f"Pin down inputs, outputs, and edge cases for: {goal}"),
        (f"Design the {language} module", f"Choose functions/classes and data flow for {_code_artifact_name(goal, language)}"),
        (f"Implement in {language}", f"Write the core logic in {_code_artifact_name(goal, language)} following {language} conventions"),
        ("Write tests", f"Add {test_name} covering happy path and edge cases"),
        ("Verify", f"Run the {language} toolchain (lint + tests) and fix findings"),
    ]
