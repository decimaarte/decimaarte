# Décima Arte — site

Site estático em Jekyll, hospedado no GitHub Pages, domínio próprio: **decimaarte.com.br**.

## Status atual

- ✅ Site no ar em decimaarte.com.br (GitHub Pages + domínio via Registro.br)
- ✅ Painel de edição visual ativo em `/admin` (Sveltia CMS)
- ✅ Newsletter configurada (Beehiiv), com botão no header e CTA ao fim de cada matéria
- ✅ Comentários via Supabase (login Google). O texto dos comentários é mostrado só como texto, nunca como HTML.
- ✅ Rascunhos: campo "Publicar no site?" nas matérias e promoções. Desligado = `published: false`, fica só no painel.
- ✅ Ofertas com validade: o card mostra "Preço visto em" e a oferta sai da página depois do prazo (Textos do site > Frases e avisos). Sem oferta no prazo, a página mostra um recado com Telegram e YouTube.
- ✅ Página do autor em `/autor/deivisson-freitas/` e dados de notícia (NewsArticle) em `_includes/schema-materia.html`.

## Estrutura do projeto

- `_posts/` — matérias do site (notícias, curiosidades dev, gameplays)
- `_promocoes/` — produtos em promoção/afiliado (a pasta precisa existir, mesmo vazia: os robôs usam)
- `_arquivo/promocoes-ate-2026-10/` — cópia das 151 ofertas antigas; fica fora do site
- `_data/promo_categorias.yml` — botões de categoria da página Promoções
- `_data/textos.yml` — textos institucionais reutilizáveis (avisos, introduções, textos de card)
- `_layouts/` — templates (default, post, home, page, category, tag)
- `_includes/` — componentes reutilizáveis (header, footer)
- `assets/css/style.css` — estilo do site (cores no topo, em `:root` = tema light e `[data-theme="dark"]` = tema dark)
- `admin/config.yml` — configuração do painel de edição (Sveltia CMS)

## Robôs (GitHub Actions)

O GitHub desliga sozinho os robôs agendados de repositório público depois de 60 dias sem nenhuma mudança. Se isso acontecer: aba **Actions** → abre o robô → **Enable workflow**.

### Matéria agendada

- **Pelo painel**: "Publicar no site?" ligado e a **Data** no futuro (horário de Brasília, qualquer minuto). Salvou, está agendada. Normalmente entra no ar uns 30 segundos depois de virar o minuto: o robô pede a atualização 15 s antes, pra descontar a demora do site. Num dia lento do GitHub pode levar alguns minutos.
- **Mudar a hora, desligar ou apagar**: é só salvar no painel. O robô relê a agenda e vale o que estiver salvo.
- **Por outra ferramenta, direto no repositório**: criar em `_posts/`, na `main`, um arquivo `AAAA-MM-DD-nome-da-materia.md` (sem acento no nome) com `published: true` e `date: 2027-01-05T15:54:00-03:00`. O `-03:00` (Brasília) é obrigatório: sem ele a matéria pode sair **3 horas antes**.
- **Como funciona**: `.github/workflows/publicar_agendadas.yml`. Longe da hora, a rodada espera no ambiente `espera` (Settings > Environments > `espera` > **Wait timer: 30**), que não gasta máquina do GitHub. Perto da hora, o robô fica de prontidão. Sem o Wait timer funciona igual, mas ocupa uma máquina o tempo todo.
- Se uma matéria não entrar, o robô tenta 3 vezes e abre um aviso em **Issues**.
- O repositório é público: quem procurar aqui consegue ler a matéria agendada antes da hora.

## Onde mexer no dia a dia

**Pelo painel `/admin` (sem tocar em código):**
- Matérias novas, promoções, e as páginas fixas (Sobre, Contato, Apoie o projeto, Política de Privacidade)
- Textos institucionais reutilizáveis (avisos, cards, rodapé)

**Direto no código (mudanças estruturais, não pelo painel):**
- Cores e tema → `assets/css/style.css`
- Menu do site → `_config.yml`, lista `nav`
- Estrutura do header/footer → `_includes/`
- Layout de matérias/páginas → `_layouts/`

### Matéria, menu e assuntos
- **Linha fina** (a segunda linha, em roxo, embaixo do título): campo `subtitulo` na matéria. Vazio = o site usa a 1ª frase do resumo, se ela tiver até 170 letras.
- **Tempo de leitura**: palavras do texto ÷ `leitura_palavras_por_minuto` (200, em `_config.yml`), arredondado.
- **Menu e faixa de assuntos**: nomes e endereços em `_data/assuntos.yml`. Um link só aparece quando já existe matéria naquela categoria ou tag; na primeira publicada, aparece sozinho.
- **Leia mais no meio do texto**: uma lista em que cada linha é só um link pra outra matéria do site ganha a bolinha colorida sozinha.
- **Jogo da matéria** (campo `jogo`): aparece no caminho do alto (Início / Notícias / jogo). Com 2 ou mais matérias do mesmo jogo, aparece o botão que abre todas, em `/jogos/#nome-do-jogo`.
- **Redes do autor**: `_data/autor.yml`, lista `redes`. Rede sem endereço não aparece.
- **Continue lendo**: 4 matérias, primeiro as do mesmo jogo, depois as que têm uma tag em comum.

## Painel de edição visual — acesso

Acessa `decimaarte.com.br/admin` no navegador e loga com um **token de acesso pessoal (PAT)** do GitHub:

1. GitHub → foto de perfil → **Settings** → **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**
2. "Repository access" → **Only select repositories** → seleciona `decimaarte/decimaarte`
3. "Permissions" → "Repository permissions" → **Contents: Read and write**
4. Gera e copia o token (só aparece uma vez — guarda num lugar seguro, nunca em arquivo do repositório)
5. Cola o token na tela de login do `/admin`

**Atenção com edições diretas no GitHub:** o painel e o código-fonte editam os mesmos arquivos. Se for editar algo manualmente no GitHub que também existe no painel (páginas fixas, textos institucionais), sempre baixa a versão mais recente do repositório antes de mexer na cópia local, pra não sobrescrever uma edição feita pelo painel.

## Testar localmente (opcional, precisa de Ruby instalado)

gem install bundler jekyll
bundle exec jekyll serve

Abre em `http://localhost:4000`.

## Ativando a aba "Guias" no futuro

Quando o primeiro guia estiver pronto:
1. Descomenta as linhas de `Guias` no `nav` do `_config.yml`
2. Usa a collection `_guias` (já configurada) pra criar os arquivos, ou adapta pra posts com categoria `guias`
