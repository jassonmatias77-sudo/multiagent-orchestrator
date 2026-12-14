# multiagent-orchestrator

Orquestrador multiagente **determinístico e auditável**: planeja tarefas em grafo de dependências, despacha para agentes especializados (pesquisa → escrita → revisão), controla execução (retries, falhas isoladas), exige **aprovação humana para ações sensíveis** e produz **evidência medida** — não estimativa.

O núcleo usa **somente stdlib** (zero dependências). Um adaptador opcional conecta Ollama local para geração de prosa; sem ele, tudo roda offline com resultados reprodutíveis.

## Demonstração medida (offline, reproduzível)

```
python main.py --demo --topic rag
```

Resultado da execução de referência (2026-12-14, `samples/evidencia.json`):

| Métrica | Valor |
|---|---|
| Tarefas concluídas | 3/3 (pesquisa, escrita, revisão) |
| Score do revisor | 1.0 — veredito `approved` |
| Artigo gerado | 1127 caracteres, salvo via gate de aprovação |
| Ações sensíveis | 1 aprovada / 0 negadas (log JSONL de auditoria) |
| Tempo total | 8 ms |
| Testes | 22 (unittest, 0 dependências) |

## Arquitetura

```mermaid
flowchart LR
    U[CLI / API FastAPI] --> O[Orquestrador]
    O -->|planeja DAG| T1[pesquisa]
    T1 -->|fatos| T2[escrita]
    T2 -->|artigo| T3[revisão]
    T3 -->|score < 0.7 + feedback| T2
    T2 -->|write_file| G[ApprovalGate]
    G -->|decisão| L[(approvals.jsonl)]
    O <--> B[MessageBus]
    O --> R[(run.jsonl)]
```

- **Orquestrador central** (`forge/orchestrator.py`): plano em DAG, despacho por dependências, controle de execução (exceções de agente não derrubam o run), retry com feedback do revisor (máx. 2), relatório final estruturado.
- **Agentes especializados** (`forge/agents/`): pesquisador (corpus curado determinístico), redator (template offline ou LLM), revisor (checklist objetivo → score 0..1).
- **Comunicação** (`forge/bus.py`): barramento pub/sub com histórico limitado — agentes não se conhecem entre si.
- **Aprovação humana** (`forge/approval.py`): ações sensíveis (`write_file`, `run_command`, `send_message`, `delete`) exigem decisão `auto`/`deny`/`interactive`; toda decisão é registrada em JSONL.
- **LLM opcional** (`forge/llm.py`): adaptador Ollama via stdlib (`urllib`); indisponível → modo determinístico offline.
- **API** (`api.py`): FastAPI opcional (`POST /run`, `GET /health`); Dockerfile inclui usuário sem privilégios.

## Como rodar

```bash
# testes (stdlib apenas)
python -m unittest discover -s tests -v

# demonstração offline com evidência medida
python main.py --demo --topic rag        # corpus: rag | agentes | ml

# com aprovação manual por terminal
python main.py --topic rag --gate interactive

# API (opcional)
pip install -r requirements-api.txt
uvicorn api:app --port 8000
# POST /run {"topic": "rag", "gate": "auto"}
```

## Princípios de engenharia

1. **Evidência medida**: todo número publicado vem de `data/evidencia.json` gerado pelo próprio run.
2. **Determinismo offline**: mesmas entradas, mesmas saídas — avaliação reprodutível em CI, sem GPU nem rede.
3. **Segurança por padrão**: ação sensível nunca é silenciosa; gate nega por padrão em `deny`; container roda sem privilégios.
4. **Observabilidade**: log JSONL de cada evento (task_start/end, retry, aprovação) para auditoria.

## Limitações conhecidas

- O corpus offline cobre 3 tópicos curados; fora deles a pesquisa falha de forma controlada (por diseño — falha clara > alucinação).
- A revisão é checklist léxico/estrutural, não julgamento semântico por LLM.
- O barramento é em memória (processo único); persistência/distribuição fica fora do escopo.
- Retry reexecuta escrita+revisão; não há rollback de artefatos já salvos (o gate registra cada decisão).

## Licença

MIT — ver [LICENSE](LICENSE).

---
Parte do portfólio de [J.M. Pedrosa — Engenharia de IA](https://github.com/jassonmatias77-sudo).