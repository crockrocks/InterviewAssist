"""RAGAS scores for a sample of screenings, logged to MLflow."""
import math
import sys
import types


def _let_ragas_import() -> None:
    """RAGAS 0.4 imports a class newer langchain-community no longer ships. It is only used for Vertex models."""
    vertex = types.ModuleType('langchain_community.chat_models.vertexai')
    vertex.ChatVertexAI = type('ChatVertexAI', (), {})
    sys.modules.setdefault(vertex.__name__, vertex)


def compute_and_log_ragas(question: str, answer: str, contexts: list[str], screening_score: int) -> dict:
    _let_ragas_import()
    # Imported here because RAGAS and MLflow add several seconds to startup.
    import mlflow
    from datasets import Dataset
    from langchain_core.embeddings import Embeddings
    from ragas import evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import AnswerRelevancy, Faithfulness

    from config import Config
    from llm_factory import get_llm
    from retrieval.embeddings import embed_batch

    class LocalEmbeddings(Embeddings):
        def embed_documents(self, texts):
            return embed_batch(texts)

        def embed_query(self, text):
            return embed_batch([text])[0]

    llm = LangchainLLMWrapper(get_llm())
    result = evaluate(
        Dataset.from_dict({'user_input': [question], 'response': [answer], 'retrieved_contexts': [contexts]}),
        metrics=[
            Faithfulness(llm=llm),
            AnswerRelevancy(llm=llm, embeddings=LangchainEmbeddingsWrapper(LocalEmbeddings()), strictness=1),
        ],
        show_progress=False,
    )
    # Each metric comes back as a list with one value per row; a failed metric is NaN.
    scores = {name: float(result[name][0]) for name in ('faithfulness', 'answer_relevancy')}
    scores = {name: round(value, 3) for name, value in scores.items() if not math.isnan(value)}
    if scores:
        mlflow.set_tracking_uri(Config.MLFLOW_TRACKING_URI)
        mlflow.set_experiment(Config.MLFLOW_EXPERIMENT_NAME)
        with mlflow.start_run():
            mlflow.log_params({'passages': len(contexts), 'model': Config.MODEL})
            mlflow.log_metrics({**scores, 'screening_score': screening_score})
    return scores
