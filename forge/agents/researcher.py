"""Agente pesquisador: busca fatos em um corpus curado e determinístico.

Em modo offline usa o corpus embutido; com Ollama disponível, pode enriquecer
a síntese — mas a recuperação em si é sempre determinística (mesma entrada,
mesma saída), o que mantém a avaliação reprodutível.
"""
from __future__ import annotations

from ..models import AgentResult, Kind, Task

# Corpus curado: tópicos cobertos pela demonstração offline.
CORPUS: dict[str, list[dict[str, str]]] = {
    "rag": [
        {
            "fact": "RAG (Retrieval-Augmented Generation) combina recuperação de documentos com geração por LLM, reduzindo alucinações.",
            "source": "Lewis et al., 2020 — Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
        },
        {
            "fact": "A qualidade de um pipeline RAG depende criticamente do chunking e da recuperação híbrida (semântica + lexical).",
            "source": "Práticas de engenharia de busca semântica, 2024",
        },
        {
            "fact": "Groundedness mede se cada afirmação da resposta está ancorada no contexto recuperado; é a métrica central anti-alucinação.",
            "source": "Literatura de avaliação de RAG (RAGAS e similares), 2023-2025",
        },
        {
            "fact": "Reranking com cross-encoder melhora a precisão da recuperação ao reordenar candidatos do banco vetorial.",
            "source": "Bibliotecas de busca vetorial (Qdrant, Vespa), documentação técnica",
        },
        {
            "fact": "Bancos vetoriais como Qdrant e pgvector indexam embeddings para busca por similaridade de cosseno em larga escala.",
            "source": "Documentação oficial de Qdrant e PostgreSQL/pgvector",
        },
    ],
    "agentes": [
        {
            "fact": "Agentes de IA usam function calling para transformar intenções em chamadas estruturadas a ferramentas externas.",
            "source": "Especificações de tool use de provedores de LLM, 2023-2025",
        },
        {
            "fact": "Avaliar um agente exige julgar a trajetória de tool calls, não apenas a resposta final.",
            "source": "Práticas de avaliação de agentes, 2025",
        },
        {
            "fact": "Ações sensíveis (escrever arquivos, executar comandos) devem passar por aprovação humana ou guardrails explícitos.",
            "source": "Diretrizes de segurança operacional de agentes, 2024-2025",
        },
        {
            "fact": "Memória contextual e registro de atividades (logs estruturados) são pré-requisitos de depuração de sistemas agênticos.",
            "source": "Práticas de observabilidade de LLM, 2024-2025",
        },
    ],
    "ml": [
        {
            "fact": "Engenharia de atributos e validação cruzada são o núcleo de qualquer pipeline de machine learning clássico.",
            "source": "Literatura padrão de ML aplicado",
        },
        {
            "fact": "Versionamento de dados e modelos (DVC, MLflow) é o que separa experimento reproduzível de resultado irrepetível.",
            "source": "Práticas de MLOps",
        },
        {
            "fact": "Monitoramento de desempenho em produção detecta data drift e degradação de modelo que métricas de treino não mostram.",
            "source": "Práticas de MLOps e observabilidade de modelos",
        },
    ],
}


class ResearcherAgent:
    name = "researcher"
    kind = Kind.RESEARCH

    def handle(self, task: Task) -> AgentResult:
        topic = str(task.payload.get("topic", "")).lower()
        key = next((k for k in CORPUS if k in topic), None)
        if key is None:
            return AgentResult(
                False,
                {},
                f"corpus offline não cobre o tópico {topic!r} "
                "(tópicos: %s)" % ", ".join(sorted(CORPUS)),
            )
        facts = CORPUS[key]
        return AgentResult(True, {"facts": facts, "corpus_key": key})