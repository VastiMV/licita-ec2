# Arquitetura

Domínio de negócio em [`DOMINIO.md`](DOMINIO.md).

**Produção (este repositório): 1 EC2 na AWS com `docker compose`** —
`deploy/ec2/docker-compose.yml` sobe `caddy` (HTTPS), `frontend`, `backend`,
`docs` (site da documentação), `worker` e `beat` (Celery), `postgres` e
`rabbitmq`, mais os passos `migrate` e `permissoes`. Detalhes na seção
"Produção — EC2 com docker compose" e em [`deploy/ec2/README.md`](https://github.com/VastiMV/licita-ec2/blob/main/deploy/ec2/README.md).

### Visão geral (produção)

Desenhado a partir de `deploy/ec2/docker-compose.yml`, `deploy/ec2/Caddyfile`
e dos clientes em `backend/apps/integracoes/clients/`, `capag/sync.py` e
`notificacoes/telegram.py`.

```mermaid
flowchart LR
    pessoa["Pessoa no navegador"]
    sentinela["Sentinela<br/>(extensão do Chrome)"]

    subgraph ec2["EC2 (docker compose)"]
        caddy["caddy<br/>HTTPS"]
        frontend["frontend<br/>Angular + nginx"]
        docs["docs<br/>MkDocs + nginx"]
        backend["backend<br/>Django + DRF (Daphne)"]
        worker["worker<br/>Celery"]
        beat["beat<br/>Celery (um só)"]
        postgres[("postgres 16")]
        rabbitmq[["rabbitmq"]]
    end

    subgraph fora["Fontes externas"]
        pncp["PNCP"]
        dados["Dados Abertos<br/>Compras.gov"]
        portal["Portal da<br/>Transparência"]
        tesouro["Tesouro<br/>(CAPAG)"]
        telegram["Telegram"]
        cnet["Compras.gov<br/>(tela do fornecedor)"]
    end

    pessoa --> caddy
    sentinela -- "/api/sentinela/" --> caddy
    sentinela -- "lê na aba logada" --> cnet
    caddy -- "/api/*" --> backend
    caddy -- "/documentacao* (com passe)" --> docs
    caddy -- "resto" --> frontend
    backend --> postgres
    backend -- "enfileira" --> rabbitmq
    beat -- "agenda" --> rabbitmq
    rabbitmq --> worker
    worker --> postgres
    backend -- "busca" --> pncp
    backend -- "busca" --> dados
    worker --> pncp
    worker --> dados
    worker --> portal
    worker --> tesouro
    worker --> telegram
```

O servidor **nunca** fala com a tela do fornecedor no Compras.gov: só a
Sentinela, na aba que a pessoa já abriu e logou (ver `COMPRAS_GOV.md`).

O desenho abaixo e a seção "Pods" descrevem a **alternativa Kubernetes**
(`k8s/`), usada pelo repositório original.

## Visão geral (alternativa Kubernetes)

```
                         ┌───────────────┐
        internet ───────►│   Ingress     │
                         └──────┬────────┘
                    ┌───────────┴────────────┐
                    ▼                        ▼
           ┌─────────────────┐      ┌──────────────────┐
           │  frontend (svc) │      │  backend (svc)    │
           │  Angular (nginx)│      │  Django + DRF      │
           └─────────────────┘      └────────┬──────────┘
                                              │
                          ┌───────────────────┼────────────────────┐
                          ▼                   ▼                    ▼
                 ┌────────────────┐  ┌─────────────────┐  ┌────────────────┐
                 │ postgres (sts) │  │ rabbitmq (svc)   │  │ celery-worker   │
                 │ PVC            │  │                  │  │ celery-beat     │
                 └────────────────┘  └────────┬─────────┘  └────────┬────────┘
                                               └─────────────────────┘
                                          (worker/beat consomem do broker)
```

Namespace único por enquanto: `inside-solutions-licita` (ver `k8s/namespace.yaml` —
manifests já usam esse nome; o valor `licita` que aparecia aqui antes nunca foi o real).

## Framework

- **Backend:** Django (última versão estável) como API via Django REST
  Framework. Sem views server-side renderizadas — só JSON.
- **Frontend:** Angular (última versão estável), consumidor web da API.
  Servido como estático (build de produção) atrás de nginx no próprio pod.
- **Mobile (futuro):** Flutter, ou outro framework nativo/híbrido, consumindo
  a mesma API DRF. Não implica mudança no backend — é só mais um client.

### Backend — organização em apps Django

| App | Responsabilidade |
|---|---|
| `accounts` | usuários, autenticação (JWT), perfil |
| `catalogo` | model `Pdm`, sincronização do catálogo de materiais |
| `licitacoes` | busca de oportunidades (live, cruza PNCP + catálogo), os models `OportunidadeSalva`/`EventoOportunidadeSalva` (lista salva + histórico) e a **Torre de Controle**: `torre.py` (etapas), `encerradas.py` (saídas), os models `ParticipacaoCompra`/`ItemParticipado`/`DocumentoFinanceiro`/`Entrega` e as sincronias diárias `sincronia_pncp.py`/`sincronia_transparencia.py`/`conferencia_diaria.py`; os relatórios (`relatorio.py` da licitação, `relatorio_mensal.py`, `mercado.py`) e `PropostaDoItem`/`ItemAcompanhado`/`MercadoDoItem` — ver [`TORRE.md`](TORRE.md) |
| `sentinela` | API da extensão do Chrome: `captura/` (o que a página do Compras.gov recebeu → `ingestao.py`), `ronda/` (o que ela consulta sozinha → `ronda.py`), `tarefas/` (tirar favorito pela lixeira), `avisos/` (os "Precisa de você" para o balão do Windows, GEN-104), `camada/`, `pulso/` — ver [`SENTINELA.md`](SENTINELA.md) |
| `notificacoes` | o **sino** (`Notificacao`, uma por fato; `Leitura` por pessoa), em duas partes: `PRECISA_DE_VOCE` (`models.py`, com os urgentes do financeiro `FINANCEIRO_URGENTE` desde o GEN-111) e "Para saber" (GEN-104); e o envio ao **Telegram** (`telegram.py`, Celery), só dos "Precisa de você" |
| `tenants` | model `Tenant` (uma linha só hoje) e `tenant_atual()`, o único ponto que resolve de quem é a requisição — ver `DOMINIO.md` |
| `empresas` | model `Empresa` — os CNPJs com que a equipe disputa (não confundir com `fornecedores`, que é de quem ela compra) |
| `documentos` | dossiê de habilitação da empresa: catálogo da Lei 14.133, a vaga de cada documento, as versões com validade e o histórico — ver `DOMINIO.md` |
| `fornecedores` | model `Fornecedor` — o cadastro compartilhado de quem a empresa compra para revender; é a base que o Cotador amarra a cada item |
| `produtos` | Fabricante › Marca › Modelo, a afinidade fornecedor↔fabricante e a tabela de preços (`PrecoFornecedor`) que o Cotador alimenta |
| `propostas` | a etapa depois do Cotador: a proposta em Word (modelo do cliente), os documentos de habilitação conferidos e os arquivos da licitação |
| `financeiro` | contas a pagar e a receber, contas bancárias, transferências, repetição e o calendário (GEN-109). A regra mora em `servicos.py`; toda escrita grava um `Evento` (histórico). Financeiro da licitação (GEN-110): `licitacao.py` (empenho, entregas, notas, Portal, andamento da Torre), `previsao.py` (dias úteis com `holidays`), `notas.py` (XML da NF-e/CT-e com `defusedxml`), `sinais.py` (empenho gravado vira conta) e `views_licitacao.py`. Segurança e avisos (GEN-111): `boleto.py` (lê a linha digitável, código próprio, ADR-004), `seguranca.py` (conferência do favorecido e do boleto antes de pagar) e `avisos.py` (avisos na hora e o processo das 7h50). Gestão (GEN-112): `gestao.py` (plano de contas, centros de custo, retenção, resumo do fornecedor), `lucro.py` (lucro previsto × real, com `apps/cotador/formulas.py`) e `views_gestao.py`. Relatórios (GEN-113): `conciliacao.py` (extrato OFX lido com a `ofxtools` — escolhida pela manutenção ativa, licença GPL-3.0, ADR-006 —, casamento e diferença de saldo), `relatorios.py` (resultado do mês em caixa e competência; planilha do contador com `openpyxl`) e `views_relatorios.py`. Ver `DOMINIO.md`, seções "Financeiro — base", "Financeiro — licitação", "Financeiro — segurança e avisos", "Financeiro — gestão" e "Financeiro — relatórios", e `docs/specs/financeiro-*` |
| `capag` | nota CAPAG (Tesouro) de municípios e estados — o selo do card |
| `cotador` | formação de preço de uma oportunidade (`Cotacao`/`ItemCotacao`/`OfertaFornecedor`), a conta em `formulas.py` e a proposta em .xlsx (`planilha.py`). App próprio, e não um campo novo no cotador antigo de `licitacoes`: os dois respondem perguntas diferentes e os nomes de campo colidiriam — ver a docstring de `apps/cotador/models.py` |
| `filtros`, `alertas` | **saíram do plano** (`feat-remover-legado`, 20/09/2026). O aviso ao usuário passa a ser o sino do Licita e o Telegram, alimentados pela Sentinela e pelas sincronias — ver `TORRE.md` |
| `integracoes` | clients HTTP para PNCP, compras.gov.br (inclusive Dados Abertos: resultados e atas por fornecedor) e Portal da Transparência (`clients/transparencia.py`), isolados do resto (mockáveis nos testes) |
| `armazenamento` | onde os arquivos ficam — interface única, drivers registráveis (Cloudflare R2, AWS S3, disco local) e a configuração que o cliente edita na tela; ver a seção "Armazenamento de arquivos" |
| `config/` (não é app) | settings (`environment.py` é a única porta para variável de ambiente), ASGI, Celery e rotas |

### Frontend — organização Angular

- Standalone components (padrão atual do Angular), lazy-loaded por feature,
  em `pages/`: `torre/` (a tela inicial: quadro, estágio aberto, lista por
  etapa e o cartão — ver [`TORRE.md`](TORRE.md), seção 9), `oportunidades/`
  (busca e salvas), `ciclo/` (Cotador, Propostas, Encerradas, Descartadas),
  `empresas/`, `fornecedores/`, `produtos/`, `financeiro/` (calendário,
  contas a pagar e a receber, contas bancárias — GEN-109; o financeiro da
  licitação em `financeiro/licitacao/` — GEN-110; a conferência do
  favorecido no modal de pagar — GEN-111; categorias e centros de custo em
  `financeiro/categorias/` e o lucro na página da licitação — GEN-112; a
  conciliação em `financeiro/conciliacao/` — GEN-113), `relatorios/`
  ("Mês a mês" e, desde o GEN-113, `relatorios/resultado/`: resultado do mês
  e planilha do contador), `configuracoes/`,
  `auth/`.
- `layout/`: o menu (`sidebar/`, com a contagem por etapa), o topo
  (`navbar/` + `topo-status/`: empresa, Radar, Sentinela, sino) e o `shell/`.
- **Largura** (`shell.component.scss`): o conteúdo tem no máximo 1060px,
  menos na Torre e nas **telas com tabela** (Descartadas, Encerradas,
  Fornecedores, Relatórios…), que usam a janela toda. Formulários continuam
  estreitos. Por quê (11/11/2026, GEN-51): com 1060px as tabelas rolavam de
  lado. Só tabela, não todas as telas: decisão da operação.
- Cores, espaçamentos e letra só em `src/styles/_tokens.scss` (nenhum
  componente declara cor solta). O visual segue o protótipo "Licita v1.0".
- Um `ApiService`/`HttpInterceptor` central cuida do token JWT e do refresh.
- Consome só a API DRF — nenhuma lógica de negócio (matching de filtro,
  parsing de catálogo) duplicada no frontend.

## Autenticação

Angular é client puro da API DRF — não há sessão server-side compartilhada, o
que combina com o requisito de pods efêmeros/escaláveis. Mecanismo:
`djangorestframework-simplejwt` (access + refresh token).

### Fluxo

Conferido no código em 11/11/2026 (`apps/accounts/views.py`,
`serializers.py`, `config/settings/base.py`, `core/auth/` no frontend).

1. `POST /api/auth/login/` — recebe `email`/senha, devolve o `access` no
   corpo e grava o `refresh` como cookie `httpOnly`, `Secure`,
   `SameSite=Lax`, **só no caminho `/api/auth/`** (não vai para o resto da
   API). O `refresh` leva a hora da entrada (`login_em`).
2. Angular guarda o `access` **em memória** (campo privado do `AuthService`),
   nunca em `localStorage`/`sessionStorage` — reduz o que um XSS consegue
   roubar de forma persistente.
3. O interceptor (`auth.interceptor.ts`) põe `Authorization: Bearer <access>`
   em toda chamada à API.
4. Resposta `401` dispara `POST /api/auth/refresh/` (o cookie vai junto
   sozinho). Várias chamadas ao mesmo tempo dividem **uma** renovação. Com o
   `access` novo, repete a chamada original. Se a renovação falhar, limpa a
   sessão e manda para `/login`.
5. **Recarregar a página** apaga o `access` da memória: o guard
   (`auth.guard.ts`) tenta a renovação antes de mandar para o login.
6. **O login vale 12 horas desde a entrada**, mesmo com uso
   (`SESSAO_MAXIMA_HORAS`, padrão 12). A renovação confere `login_em`; passou
   do prazo, responde 401 e apaga o cookie. Cada renovação troca o `refresh`
   e põe o velho na lista negra (`ROTATE_REFRESH_TOKENS`,
   `BLACKLIST_AFTER_ROTATION`).
7. `POST /api/auth/logout/` põe o `refresh` na lista negra e apaga os cookies
   do `refresh` e do passe da documentação; o Angular descarta o `access`.

| Item | Valor padrão | Variável |
|---|---|---|
| `access` | 15 minutos | `JWT_ACCESS_LIFETIME_MINUTES` |
| `refresh` | o menor entre 30 dias e o limite do login, ou seja, **12 horas** | `JWT_REFRESH_LIFETIME_DAYS`, `SESSAO_MAXIMA_HORAS` |

```mermaid
sequenceDiagram
    autonumber
    participant N as Navegador (Angular)
    participant B as backend /api/auth/
    participant A as resto da API

    N->>B: POST login/ (email, senha)
    B-->>N: access (corpo) + cookie refresh (httpOnly, path /api/auth/, login_em)
    N->>A: GET ... com Bearer access
    A-->>N: 200
    Note over N,A: depois de 15 min o access vence
    N->>A: GET ... com Bearer access vencido
    A-->>N: 401
    N->>B: POST refresh/ (cookie vai sozinho)
    alt menos de 12h desde a entrada
        B-->>N: access novo + refresh novo (o velho vai para a lista negra)
        N->>A: repete o GET
        A-->>N: 200
    else passou de 12h ou refresh inválido
        B-->>N: 401 + apaga o cookie
        N->>N: limpa a sessão e vai para /login
    end
    N->>B: POST logout/
    B-->>N: lista negra + apaga cookies (refresh e passe da documentação)
```

### Implicações de infraestrutura

- Cookie `httpOnly` exige `withCredentials: true` no Angular e
  `CORS_ALLOW_CREDENTIALS = True` + `CORS_ALLOWED_ORIGINS` explícito no
  Django (nunca `*` quando `credentials` está ligado).
- `/api/auth/refresh/` fica sujeito a CSRF (é o único endpoint de auth que
  depende de cookie); os demais usam só o header `Authorization` e não
  precisam de CSRF token.
- Sessão de admin do Django continua disponível em `/admin/` (cookie de
  sessão padrão), só para operação interna — não é o mecanismo usado pelos
  clients.

### Passe da documentação (`/documentacao`, GEN-63, 10/11/2026)

O site da documentação é estático (MkDocs, imagem `licita-ec2-docs`) e fica
atrás do **mesmo login**. O navegador não manda para `/documentacao` nem o
`access` (está na memória da página) nem o cookie do `refresh` (só vale em
`/api/auth/`). Por isso:

1. Menu **Documentação** → tela `/abrir-documentacao` (já protegida pelo
   login) → `POST /api/auth/documentacao/`.
2. O backend devolve o **passe**: cookie `licita_docs`, assinado
   (`django.core.signing`), `httpOnly`, `path=/documentacao`, que vence
   junto com o login (claim `login_em` + `SESSAO_MAXIMA_HORAS`).
3. A cada página, o **Caddy** pergunta a `GET /api/auth/documentacao/verificar/`
   (`forward_auth`): **204** entra; **302** volta para `/abrir-documentacao`
   (que, sem login, cai no login). Usuário desativado perde o passe.
4. Sair (`logout`) apaga o passe.

```mermaid
sequenceDiagram
    participant N as Navegador
    participant F as Licita (Angular)
    participant C as Caddy
    participant B as Backend
    participant D as docs (nginx)
    N->>F: menu "Documentação"
    F->>B: POST /api/auth/documentacao/ (Bearer)
    B-->>N: cookie licita_docs (path /documentacao)
    N->>C: GET /documentacao/...
    C->>B: forward_auth verificar/
    B-->>C: 204 (ou 302 → /abrir-documentacao)
    C->>D: página estática
    D-->>N: página
```

## Pods (alternativa Kubernetes)

Um pod por responsabilidade, todos **stateless e efêmeros** (nada em disco
local que não seja regenerável), para escala horizontal sem coordenação:

| Deployment | Réplicas iniciais | Escala horizontal |
|---|---|---|
| `frontend` | 1 | sim — estático, sem estado |
| `backend` | 1 | sim — sem sessão em memória; auth é JWT |
| `sincronizador-catalogo-pdm`¹ | 1 | sim — várias réplicas concorrem na mesma fila |
| `celery-beat` | 1 | **não** — agendador é singleton por definição; nunca escalar além de 1 réplica |

¹ Nome do Deployment de worker Celery — nomeado pela task que roda hoje
(`catalogo.sincronizar_catalogo_pdm`, única existente), não "celery-worker"
genérico. Ver comentário em
`k8s/backend/sincronizador-catalogo-pdm-deployment.yaml` para o que fazer
quando outras tasks ganharem workers — decidir então entre renomear de
volta pra genérico ou rotear por fila dedicada.

`postgres` e `rabbitmq` não são `Deployment`: `postgres` é `StatefulSet` (ver
abaixo); `rabbitmq` roda como `StatefulSet` de 1 réplica nesta fase (fila
única, sem cluster) — reavaliar cluster de 3 nós só se o volume justificar.

### Assíncrono — Celery + RabbitMQ

Tudo que depende de rede externa ou é demorado sai do request/response e vira
task Celery, com RabbitMQ como broker:

| Task | Gatilho | Frequência |
|---|---|---|
| `sincronizar_catalogo_pdm` | Celery Beat | diária (ou sob demanda via endpoint admin) |
| `licitacoes.sincronizar_pncp` | Celery Beat | segunda a sexta, 8h (Brasília) — vitórias e atas da empresa; ver `TORRE.md` |
| `licitacoes.sincronizar_transparencia` | Celery Beat | segunda a sexta, 8h10 — empenho, liquidação, pagamento federais |
| `licitacoes.conferencia_diaria` | Celery Beat | segunda a sexta, 7h45 — data/situação no PNCP, itens acompanhados, fim da vigia (atas), mercado dos itens |
| `notificacoes.enviar_telegram` | a cada aviso novo do sino de "Precisa de você" (GEN-104) | manda ao Telegram (sem chave no `.env`: não faz nada) |
| `licitacoes.completar_salva` | captura da Sentinela, quando a salva está sem órgão ou sem itens (10/11/2026), ou sem prazo ao ser criada (14/11/2026, GEN-87) | preenche pelo PNCP só o que está vazio (`completar.py`); a conferência das 7h45 pega as que ficaram para trás |
| `licitacoes.radar` | Celery Beat | todo dia, 8h e 18h (GEN-68, 14/11/2026) — compras abertas parecidas com as salvas em 30 dias e com o que a Inside ganhou, em todos os portais (`radar.py`) |
| `financeiro.manter_repeticoes` | Celery Beat | todo dia, 6h (GEN-109) — mantém 12 meses lançados à frente de cada conta que se repete; rodar de novo não duplica. Desde o GEN-110 também cria a conta dos empenhos que faltam, liga liquidações e pagamentos soltos do Portal, baixa os pendentes e recalcula as previsões |
| `financeiro.avisos` | Celery Beat | todo dia, 7h50 (GEN-111) — avisos do financeiro: vence amanhã, vencidas (a cada 3 dias), órgão atrasado, contas sem data e descasamentos; rodar de novo não repete aviso |
| `capag.sincronizar_capag` | Celery Beat | a cada 30 dias — notas CAPAG do Tesouro |
| chamadas à API do PNCP/compras.gov.br feitas por busca interativa do usuário | request síncrono da `licitacoes` view | -- ficam síncronas mesmo, são a resposta da busca; só o que não bloqueia a resposta ao usuário vira task |

**Regra: toda task fica num `tasks.py`** (ou é importada por ele). O worker
só carrega as tasks de `tasks.py` de cada app (`app.autodiscover_tasks()` em
`config/celery.py`); uma task definida em outro arquivo funciona no site, que
a importa, mas o worker a joga fora ("Received unregistered task"). Foi o que
aconteceu com `notificacoes.enviar_telegram` (estava só em `telegram.py`): de
10/11 a 19/11/2026 nenhum aviso automático chegou ao Telegram (GEN-103). O
teste `TarefasRegistradasNoWorkerTests` (`apps/notificacoes/tests.py`) confere,
num processo novo, que toda `@shared_task(name=...)` do projeto é vista pelo
worker.

Agendamento via `django-celery-beat` (schedule editável no banco/admin, não
hardcoded), substituindo o `APScheduler` embutido do protótipo — que não
sobrevive a múltiplas réplicas do pod da API.

## Banco de dados

- **PostgreSQL**, um banco por enquanto, no mesmo namespace do resto.
- Roda como **`StatefulSet`** (identidade estável de pod + volume, ao
  contrário de `Deployment`), 1 réplica nesta fase — réplica de leitura fica
  para quando houver necessidade real.
- **PVC escrito manualmente** (não dinâmico via `StorageClass` default),
  para controle explícito de tamanho, política de retenção
  (`persistentVolumeReclaimPolicy: Retain`) e localização do volume.
- **`StorageClass` dedicada**, para que o volume dos dados seja fácil de
  localizar e intervir manualmente (backup, migração) — parâmetros exatos
  (provisioner, zona) dependem de qual cluster/cloud hospeda o Kubernetes;
  a definir quando essa informação existir.
- Credenciais via `Secret` (`POSTGRES_USER`, `POSTGRES_PASSWORD`,
  `POSTGRES_DB`), nunca em `ConfigMap`.

## Armazenamento de arquivos

Documentos da empresa, edital baixado do PNCP, planilha do Cotador: tudo que
é arquivo passa por `apps/armazenamento`, e **nada no resto do projeto sabe
que existe S3**. Quem grava chama quatro métodos — `salvar`, `abrir`,
`url_temporaria`, `remover` — e qual serviço responde é decisão de
configuração.

### Por que é plugin

Um driver se registra no `ready()` do app dele (`registrar(Classe)`), e
**declara os campos que precisa** (`CAMPOS`). Isso tem duas consequências que
valem a indireção:

1. **Trocar de provedor não é deploy.** Cloudflare R2, AWS S3, MinIO e Spaces
   falam o mesmo protocolo — muda `endpoint_url` e região. Por isso não há um
   driver por fornecedor: há `drivers/s3.py`, registrado como `r2` e `s3`.
2. **A tela se desenha sozinha.** O frontend não conhece R2: ele pede
   `GET /api/armazenamento/drivers/`, recebe a lista de campos e monta o
   formulário. Um driver novo, instalado como pacote no backend, aparece na
   tela sem uma linha de Angular.

O driver `local` (disco) existe para o desenvolvimento e **para os testes**:
nenhum teste do projeto fala com bucket de verdade, pela mesma disciplina de
`integracoes`, que nunca faz rede em teste.

### Por que a configuração é registro de banco

`ConfigArmazenamento` (um por tenant) guarda driver, opções e segredos. Não é
`ConfigMap`/`Secret` porque precisa ser **por cliente** e **mudável pela tela
sem redeploy** — que é o pedido. Em troca, uma credencial de bucket passa a
morar no Postgres, então:

- o segredo é **cifrado** (Fernet) e nunca volta pela API — a tela recebe
  "definido em tal data" e só envia valor novo se alguém digitar;
- a chave da cifra — **e só ela** — vem do ambiente
  (`ARMAZENAMENTO_CHAVE_CIFRA`, no `backend-secrets`): é a única coisa que não
  pode estar junto do dado que protege. Driver, bucket, endpoint e credencial
  ficam todos no banco, na configuração do plugin daquele tenant;
- "Testar conexão" grava um byte, lê de volta e apaga, para credencial errada
  aparecer ali e não no primeiro upload.

Só `is_staff` configura (`IsAdminUser`), enquanto o produto não tiver papéis
de acesso.

### Caminho e download

A chave é `tenant/<slug>/...` desde o primeiro arquivo, mesmo com um cliente
só: um bucket com prefixo por tenant atende os dois mundos, e quem preferir
bucket separado por cliente só preenche outro bucket. Começar sem prefixo e
querer separar depois é mover arquivo, não mudar código.

**O bucket nunca é público.** O download é sempre URL assinada de curta
duração — certidão tem CNPJ, endereço e nome de sócio. O upload passa pelo
backend enquanto o teto for 50 MB (valida tipo, calcula hash, grava o
evento); quando houver arquivo grande, o mesmo driver emite URL de envio
direto e a interface não muda.

## Configuração e segredos

| Recurso | Conteúdo |
|---|---|
| `ConfigMap` `backend-config` | `DJANGO_SETTINGS_MODULE`, URLs internas de serviço, feature flags |
| `Secret` `backend-secrets` | `SECRET_KEY`, credenciais do Postgres, credenciais RabbitMQ, credenciais do provedor de e-mail, `ARMAZENAMENTO_CHAVE_CIFRA` (cifra dos segredos de `apps/armazenamento`) |
| `Secret` `postgres-secrets` | usuário/senha do banco |

## Estratégia de testes

**Nenhum código de funcionalidade entra sem teste antes dele.** Isso vale
para todo item de "Próximos passos" abaixo: os testes que especificam o
comportamento são escritos e revisados antes de escrever a implementação —
não depois, "para cobrir". Um PR que só adiciona teste depois do código é
retrabalho, não é o processo.

Ferramental é o padrão nativo de cada framework — sem introduzir runner
alternativo por preferência pessoal:

### Por camada

| Camada | Ferramenta | Escopo mínimo |
|---|---|---|
| Backend (models, serializers, regras) | `django.test.TestCase` (test runner padrão do Django, via `manage.py test`) | toda regra de `docs/DOMINIO.md` e `docs/TORRE.md` (fallback catálogo↔PNCP, etapas e saídas da Torre) tem teste antes de existir código |
| Backend (endpoints DRF) | `rest_framework.test.APITestCase` (extensão do `TestCase` padrão, já pensada para DRF) | autenticação (login, refresh, 401 sem token, logout invalida refresh), permissão, contrato de cada endpoint |
| Clients de integração (`integracoes/`) | `TestCase` + `unittest.mock`/`requests-mock` | **sem rede real nos testes** — mesma disciplina do protótipo (`tests/conftest.py` já desligava a busca do PNCP por padrão); contrato mockado a partir do `api-spec.json` e dos comportamentos documentados em `DOMINIO.md` (paginação 10–500, `/api/search/` etc.) |
| Tasks Celery | `TestCase` com `CELERY_TASK_ALWAYS_EAGER=True` | `sincronizar_catalogo_pdm`, `sincronizar_pncp`, `sincronizar_transparencia` rodam síncronas no teste, sem broker nem rede real (clients falsos com o formato real das APIs) |
| Frontend (Angular) | Vitest via `ng test` (`*.spec.ts` ao lado de cada arquivo) | `AuthService`/interceptor (refresh automático, fila de requests em 401, logout limpa estado), guards de rota, telas da Torre, menu e topo |
| Frontend (fluxo ponta a ponta) | a definir (Playwright é o candidato natural — não tem padrão nativo do Angular CLI para e2e desde a remoção do Protractor) | login → buscar → salvar → cotar — pelo menos o caminho feliz, antes de considerar uma feature "pronta" |

### CI

GitHub Actions, workflow **Testes** (`.github/workflows/testes.yml`). Roda em
todo PR para o `main`, em todo push no `main` e sob pedido:

| Parte | O que roda |
|---|---|
| backend | Postgres 16 de serviço (banco descartável), `makemigrations --check` (falha se faltar migração) e `manage.py test` |
| frontend | `npm ci`, `ng test --watch=false` e `ng build` |

Só lê o código: não publica imagem, não faz deploy, não usa segredo.

**Mudança em 20/12/2026 (GEN-58).** Antes, este texto dizia que o pipeline
bloqueava o merge, mas não havia workflow de testes: eles só rodavam na
máquina de quem programa e no build da imagem, depois do merge. Por isso os
7 testes do Radar (GEN-114) quebraram sem ninguém ver.

**A confirmar:** o workflow **avisa** (fica vermelho no PR). Para **bloquear**
o merge, a dona do repositório precisa ligar a regra do `main` no GitHub
(Settings → Branches → exigir os checks `backend` e `frontend`). Até isso ser
ligado, um PR vermelho ainda pode ser mesclado.

## O que falta definir (bloqueado em decisão externa, não técnica)

- Provisão exata da `StorageClass` (qual cluster/cloud hospeda — impacta
  `provisioner` e parâmetros de zona).
- (Resolvido) Domínio: `insidelicitacoes.com.br` no ar, apontando para o
  EC2. O `www.` redireciona para ele.
- **Backup do Postgres fora da máquina:** todo deploy faz `pg_dump` antes
  de migrar (10 mais recentes, em `/opt/licita/backups/`), mas eles ficam
  no próprio EC2. Se a máquina for perdida, vão junto. Falta copiar para
  fora (S3, por exemplo).

## CI e imagens

Build manual, não em cada push — `.github/workflows/build-image.yml`
(dropdown `frontend`/`backend`/`both`). Builda a imagem
(`frontend/Dockerfile`, `backend/Dockerfile`) e publica em
`ghcr.io/vastimv/licita-ec2-frontend` / `licita-ec2-backend`, com a tag
`latest` (produção) ou `teste` (ambiente de teste). Normalmente ninguém roda
este workflow sozinho: **Deploy EC2** e **Teste: ligar** chamam ele antes de
atualizar o servidor.

O Dockerfile do frontend roda a suíte de testes como parte do build: a
imagem só existe se os testes passaram.

## Produção — EC2 com docker compose

Este repositório roda num **EC2 só** (AWS, us-east-2, IP fixo), sem
Kubernetes: `deploy/ec2/docker-compose.yml` sobe as mesmas imagens com
Postgres, RabbitMQ, worker, beat e **Caddy** (HTTPS automático via Let's
Encrypt; faz o papel do Ingress: `/api` → backend, `/documentacao` → `docs`
(com o passe, ver "Passe da documentação"), o resto → frontend).

| Botão (GitHub Actions) | O que faz |
|---|---|
| **Deploy EC2** | gera as imagens `latest` (opcional) e roda `deploy/ec2/atualizar.sh` no servidor por SSH: baixa as imagens, roda `migrate`, sobe o que mudou e recarrega o Caddy |
| **Teste: ligar** | gera as imagens `teste` da branch escolhida e sobe `deploy/ec2/docker-compose.teste.yml` — outro banco, outras senhas, `teste.<domínio>` |
| **Teste: desligar** | para o teste (opção de apagar o banco do teste) |
| **Documentação: gerar imagem** | compila o site (`mkdocs build --strict`) e envia a imagem `licita-ec2-docs`; roda sozinho quando `docs/` muda no `main`. **Não publica**: vai para o ar no próximo Deploy EC2 |
| **Testes** | roda os testes do backend e do frontend; sozinho em todo PR e push no `main` (ver "CI") |

Segredos do GitHub: `EC2_HOST` (o IP) e `EC2_SSH_KEY` (a chave `.pem`). As
senhas do sistema ficam só no servidor, em `/opt/licita/.env` (produção) e
`/opt/licita-teste/.env` (teste), geradas na instalação — **guarde uma
cópia fora do servidor**. Passo a passo completo, inclusive recriar a
máquina do zero: [`deploy/ec2/README.md`](https://github.com/VastiMV/licita-ec2/blob/main/deploy/ec2/README.md).

## Kubernetes — o que já existe

Namespace `inside-solutions-licita` e o Deployment/Service do frontend, via
`kubectl apply -f k8s/` (sem GitOps ainda). Ver
[`k8s/README.md`](https://github.com/VastiMV/licita-ec2/blob/main/k8s/README.md) para o passo a passo, inclusive como
criar o `Secret` de pull do GHCR — nunca commitado, sempre criado
imperativamente no cluster.

## Próximos passos possíveis

`integracoes`, `catalogo` e `licitacoes` já existem, com RabbitMQ,
`sincronizador-catalogo-pdm` e `celery-beat` no ar (ver
[`DOMINIO.md`](DOMINIO.md) para o estado detalhado e os achados contra a
API real). Falta:

1. **Torre de Controle:** telas de lançamento manual, fim da vigia por
   contrato no PNCP — lista viva em
   [`Tarefas/proximo-build.md`](Tarefas/proximo-build.md). (Sentinela, sino e
   Telegram estão no ar desde 08–10/11/2026.)
2. Fechar a causa raiz da desconexão do PNCP (mitigada com retry, não
   resolvida — ver `DOMINIO.md`) e a lentidão da busca textual por termo
   genérico (~2min observados).
3. Camada 3 da busca (embedding, pod separado) — desenho já fechado em
   `DOMINIO.md`, implementação pendente.
