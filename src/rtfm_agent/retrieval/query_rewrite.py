# src/rtfm_agent/retrieval/query_rewrite.py
"""
Rewrite a question into AWS / boto3 words before searching.

People say "turn off a virtual machine"; the docs say "stop_instances". The
small embedding model doesn't know that AWS calls a VM an "instance", so
plain-English questions often land on the wrong service. An LLM does know,
so it rewrites the question, and the retriever searches with BOTH the
original and the rewrite and merges the two rankings (see Retriever).

Measured on the dev split of eval/questions_v2.json (vector + 1/page):
plain English, right page first 16 -> 23 of 92, top 5 37 -> 52; technical
75 -> 78 of 117, top 5 105 -> 106. The rewrite alone helped plain English
more but hurt technical questions (75 -> 56), hence "both, merged".
"""
from typing import Callable, Optional

from config.logging import logger
from config.settings import settings
from src.rtfm_agent.generation.llm import LLM, LLMError

# A generic glossary only. No wording from the evaluation questions, or the
# score would measure the prompt's memory instead of the method.
REWRITE_SYSTEM = """You turn a question about AWS into a short search query for the boto3 documentation.
Use the exact AWS service name and the API's own words for things, for example:
EC2 instance, EBS volume, security group, Elastic IP; S3 bucket, S3 object; IAM user, IAM role, IAM policy, access key;
Lambda function; DynamoDB table, item; SQS queue, message; SNS topic, subscription;
CloudWatch metric, alarm; CloudWatch Logs log group, log stream, log events; CloudFormation stack, template;
RDS DB instance, DB snapshot.
Include the likely boto3 method name if you know it (for example put_object).
Reply with the query only, on one line, no explanation."""


def clean_rewrite(text: str) -> str:
    """First non-empty line, without surrounding quotes or backticks."""
    for line in text.splitlines():
        line = line.strip().strip("\"'`").strip()
        if line:
            return line
    return ""


def make_llm_rewriter(llm: LLM) -> Callable[[str], str]:
    """A question -> query function. If the LLM fails, the original question
    is returned, so search still works (just without the rewrite)."""

    def rewrite(question: str) -> str:
        try:
            return clean_rewrite(llm.complete(REWRITE_SYSTEM, question)) or question
        except LLMError as e:
            logger.warning(f"Query rewrite skipped: {e}")
            return question

    return rewrite


def rewriter_from_settings(llm: LLM) -> Optional[Callable[[str], str]]:
    """The rewriter if QUERY_REWRITE is on, else None (plain search)."""
    return make_llm_rewriter(llm) if settings.QUERY_REWRITE else None
