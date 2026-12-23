from functools import cache

from fastapi import BackgroundTasks
from redis.asyncio import Redis

from src.idp_parser_edge.modules.sgs.dep import build_sgs_strategy
from src.idp_parser_edge.shared.adapters.outbound.background_job_queue import BackgroundTaskJobQueue
from src.idp_parser_edge.shared.adapters.outbound.bedrock_classifier import BedrockDocumentClassifier
from src.idp_parser_edge.shared.adapters.outbound.redis_job_repository import RedisJobRepository
from src.idp_parser_edge.shared.adapters.outbound.se_suite.document_source import SeSuiteDocumentSource
from src.idp_parser_edge.shared.adapters.outbound.se_suite.soap_client import SeSuiteSoapClient, SeSuiteWorkflowApi
from src.idp_parser_edge.shared.adapters.outbound.se_suite.workflow_gateway import SeSuiteWorkflowGateway
from src.idp_parser_edge.shared.adapters.outbound.sns_job_queue import SnsJobQueue
from src.idp_parser_edge.shared.application.ports.inbound.execute import (
    GetClassificationJob,
    MergeDocumentAndClassification,
)
from src.idp_parser_edge.shared.application.ports.outbound.job_queue import JobQueue
from src.idp_parser_edge.shared.application.use_cases.classification_element import ClassificationElementUseCase
from src.idp_parser_edge.shared.application.use_cases.get_job import GetClassificationJobUseCase
from src.idp_parser_edge.shared.application.use_cases.process_job import ProcessClassificationJobUseCase
from src.idp_parser_edge.shared.config import get_settings
from src.idp_parser_edge.shared.domain.document import DocumentType

from src.idp_parser_edge.modules.tp.dep import build_tp_strategy


@cache
def get_redis() -> Redis:
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


@cache
def get_repository() -> RedisJobRepository:
    settings = get_settings()
    return RedisJobRepository(
        get_redis(),
        ttl_seconds=settings.job_ttl_days * 24 * 3600,
        lock_ttl_seconds=settings.job_lock_ttl_seconds,
    )


@cache
def get_se_soap_client() -> SeSuiteSoapClient:
    settings = get_settings()
    return SeSuiteSoapClient(
        base_url=settings.se_base_url,
        ws_path=settings.se_ws_path,
        token=settings.se_token.get_secret_value(),
        timeout=settings.se_timeout_seconds,
        dry_run=settings.se_dry_run,
    )


@cache
def get_process_use_case() -> ProcessClassificationJobUseCase:
    settings = get_settings()
    soap = get_se_soap_client()
    se_api = SeSuiteWorkflowApi(soap, user_id=settings.se_user_id)
    repository = get_repository()
    return ProcessClassificationJobUseCase(
        repository=repository,
        lock=repository,
        document_source=SeSuiteDocumentSource(
            soap,
            user_id=settings.se_user_id,
            file_table_id=settings.se_file_table_id,
            file_table_filter_field=settings.se_file_table_filter_field,
            file_table_document_field=settings.se_file_table_document_field,
        ),
        classifier=BedrockDocumentClassifier(
            region=settings.aws_region,
            profile=settings.aws_profile,
            model=settings.bedrock_model,
            fallback_model=settings.bedrock_fallback_model,
            effort=settings.bedrock_effort,
        ),

        strategies={
            DocumentType.SGS: build_sgs_strategy(se_api, dry_run=settings.se_dry_run),
            DocumentType.TP: build_tp_strategy(se_api, dry_run=settings.se_dry_run),
            },
        workflow=SeSuiteWorkflowGateway(se_api, settings),
    )


@cache
def _sns_queue() -> SnsJobQueue:
    settings = get_settings()
    return SnsJobQueue(topic_arn=settings.sns_topic_arn, region=settings.aws_region, profile=settings.aws_profile)


def get_job_queue(background_tasks: BackgroundTasks) -> JobQueue:
    if get_settings().job_queue == "sns":
        return _sns_queue()
    return BackgroundTaskJobQueue(background_tasks, get_process_use_case())


def get_classification_use_case(background_tasks: BackgroundTasks) -> MergeDocumentAndClassification:
    return ClassificationElementUseCase(get_repository(), get_job_queue(background_tasks))


def get_job_use_case() -> GetClassificationJob:
    return GetClassificationJobUseCase(get_repository())
