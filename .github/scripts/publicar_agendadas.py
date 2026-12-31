"""
Publica matérias agendadas na hora marcada (veja .github/workflows/publicar_agendadas.yml).

O Jekyll NÃO coloca no ar post com data futura, e o GitHub Pages só reconstrói o site quando
alguém faz um commit ou pede. Este script lê a data de cada matéria em _posts/ e:

  - no aviso de mudança (push) ou no horário automático (schedule): se existe matéria agendada,
    chama uma rodada que cuida da agenda;
  - na rodada (workflow_dispatch): espera a próxima matéria, pede a atualização do site na hora
    dela, confere se entrou no ar e segue pra próxima.

O site é sempre montado com o que está no repositório naquele instante. Então matéria apagada,
adiada ou desligada não entra, mesmo que o robô já estivesse contando com ela.
"""
import glob
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

BRT = ZoneInfo("America/Sao_Paulo")
UTC = timezone.utc

DATE_RE = re.compile(
    r"^\s*(\d{4})-(\d{2})-(\d{2})"
    r"(?:[T\s]+(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?\s*(Z|UTC|[+-]\d{2}:?\d{2}|[+-]\d{2})?)?\s*$",
    re.I,
)
FRONT_RE = re.compile(r"\A\ufeff?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
NAME_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})-(.+)\.(?:md|markdown|html)$", re.I)


def parse_date(text):
    """Converte o texto do campo date: em datetime com fuso. None se não entender.

    Sem fuso, segue o que o Jekyll faz (testado em 31/12/2026): com segundos e sem aspas
    ("2027-01-05 15:54:00") ele lê como UTC, ou seja, 3 h ANTES do que parece. Nos outros
    formatos, é horário de Brasília. Por isso o certo é sempre escrever o -03:00.
    """
    text = text.strip()
    m = DATE_RE.match(text.strip("'\""))
    if not m:
        return None
    y, mo, d, hh, mm, ss, off = m.groups()
    if off is None:
        tz = UTC if ss is not None and text[:1] not in "'\"" else BRT
    elif off.upper() in ("Z", "UTC"):
        tz = UTC
    else:
        sign = -1 if off[0] == "-" else 1
        digits = off[1:].replace(":", "")
        oh = int(digits[:2])
        om = int(digits[2:4]) if len(digits) >= 4 else 0
        tz = timezone(sign * timedelta(hours=oh, minutes=om))
    return datetime(int(y), int(mo), int(d), int(hh or 0), int(mm or 0), int(ss or 0), tzinfo=tz).astimezone(UTC)


def read_post(path):
    """Devolve (título, data UTC) ou None se a matéria não vai ao ar (published: false) / sem data."""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    fm = FRONT_RE.match(text)
    front = fm.group(1) if fm else ""
    if re.search(r"^published:\s*false\s*$", front, re.I | re.M):
        return None
    title = ""
    mt = re.search(r"^title:\s*(.+?)\s*$", front, re.M)
    if mt:
        title = mt.group(1).strip().strip("'\"")
    md = re.search(r"^date:\s*(.+?)\s*$", front, re.M)
    dt = parse_date(md.group(1)) if md else None
    if dt is None:
        mn = NAME_RE.match(os.path.basename(path))
        if not mn:
            return None
        dt = parse_date("-".join(mn.groups()[:3]))
    return (title or os.path.basename(path), dt)


def load_posts(folder="_posts"):
    posts = []
    for path in sorted(glob.glob(os.path.join(folder, "**", "*.*"), recursive=True)):
        if not NAME_RE.match(os.path.basename(path)):
            continue
        r = read_post(path)
        if r:
            posts.append((r[0], r[1], path))
    return posts


<<<<<<< HEAD
ESPERA = timedelta(minutes=3)        # igual ao "Wait timer" do ambiente "espera" no GitHub
PRONTIDAO = timedelta(minutes=4)     # faltando menos que isso, fica acordado até a hora
=======
ESPERA = timedelta(minutes=30)        # igual ao "Wait timer" do ambiente "espera" no GitHub
PRONTIDAO = timedelta(minutes=40)     # faltando menos que isso, fica acordado até a hora
# O pedido sai um pouco antes da hora, pra descontar o tempo que o site leva pra atualizar. O limite é a
# leitura do relógio pelo Jekyll: se ele olhar a hora antes da marcada, a matéria fica de fora. Em 117
# atualizações medidas até 31/12/2026, ele nunca começou a montar menos de 16 s depois do pedido.
ADIANTO = timedelta(seconds=15)
>>>>>>> ecc9ed9 (Agenda: pede a atualização antes da hora, descontando a demora do site)
RODADA_MAX = timedelta(hours=3)       # depois disso passa o serviço pra uma rodada nova (o limite do GitHub é 6 h)
WORKFLOW = "publicar_agendadas.yml"
SITE = "https://decimaarte.com.br"
TITULO_AVISO = "Matéria agendada não entrou no ar"


def hora_do_pedido(post):
    return post[1] - ADIANTO


def pick_due(posts, last_build_start, now):
    """Matérias que já chegaram na hora do pedido e que o último build não pegou."""
    return sorted([p for p in posts if last_build_start < hora_do_pedido(p) <= now], key=lambda p: p[1])


def pick_upcoming(posts, now):
    return sorted([p for p in posts if hora_do_pedido(p) > now], key=lambda p: p[1])


def decidir(posts, last_build_start, now):
    """O que fazer agora: ("publicar", vencidas), ("prontidao", próxima), ("esperar", próxima) ou ("nada", None)."""
    due = pick_due(posts, last_build_start, now)
    if due:
        return "publicar", due
    up = pick_upcoming(posts, now)
    if not up:
        return "nada", None
    return ("prontidao" if up[0][1] - now <= PRONTIDAO else "esperar"), up[0]


def agora():
    return datetime.now(UTC)


def gh(*args, token=None):
    env = {**os.environ, "GH_TOKEN": token} if token else None
    return subprocess.run(["gh", "api", *args], capture_output=True, text=True, env=env)


def parse_ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def fmt(dt):
    return dt.astimezone(BRT).strftime("%d/%m %H:%M")


def diz(texto=""):
    print(f"[{agora().astimezone(BRT):%H:%M:%S}] {texto}")
    resumo = os.environ.get("GITHUB_STEP_SUMMARY")
    if resumo:
        with open(resumo, "a", encoding="utf-8") as f:
            f.write(f"- {agora().astimezone(BRT):%d/%m %H:%M:%S} · {texto}\n")


def builds():
    """Últimas atualizações do site, ou None se o GitHub não respondeu."""
    r = gh(f"repos/{os.environ['REPO']}/pages/builds?per_page=30")
    if r.returncode != 0:
        print("Aviso: não consegui listar os builds do Pages:", (r.stderr or r.stdout).strip())
        return None
    return [(parse_ts(b["created_at"]), b.get("status")) for b in json.loads(r.stdout or "[]") if b.get("created_at")]


def ultimo_build_ok():
    lista = builds()
    oks = [quando for quando, estado in lista or [] if estado == "built"]
    # Plano B: sem a lista, olha a última janela que o horário automático pode ter pulado.
    return max(oks) if oks else agora() - timedelta(hours=12)


def chamar_rodada(esperar=False, continuacao=False):
    args = ["-X", "POST", f"repos/{os.environ['REPO']}/actions/workflows/{WORKFLOW}/dispatches",
            "-f", f"ref={os.environ['RAMO']}",
            "-f", f"inputs[esperar]={str(esperar).lower()}",
            "-f", f"inputs[continuacao]={str(continuacao).lower()}",
            "-f", f"inputs[pedido_em]={int(time.time())}"]
    for tentativa in range(4):
        r = gh(*args)
        if r.returncode == 0:
            return
        time.sleep(10 * (tentativa + 1))
    sys.exit("Não consegui chamar a próxima rodada: " + (r.stderr or r.stdout).strip())


def pedir_build():
    r = gh("-X", "POST", f"repos/{os.environ['REPO']}/pages/builds", token=os.environ.get("PAGES_TOKEN"))
    if r.returncode != 0:
        diz("Não consegui pedir a atualização: " + (r.stderr or r.stdout).strip())
    return r.returncode == 0


def atualizar_site(desde):
    """Garante uma atualização do site começada depois de `desde`. Devolve True quando ela termina bem."""
    for tentativa in range(3):
        novos = [b for b in builds() or [] if b[0] >= desde]
        if not any(estado in ("built", "queued", "building", None) for _, estado in novos):
            pedido = agora()
            if not pedir_build():
                time.sleep(20)
                continue
            diz("Atualização do site pedida.")
        else:
            pedido = desde
        limite = agora() + timedelta(minutes=6)
        while agora() < limite:
            time.sleep(3)
            # 5 s de folga: o relógio do GitHub pode marcar o pedido um pouco antes do nosso.
            novos = [b for b in builds() or [] if b[0] >= max(desde, pedido - timedelta(seconds=5))]
            if any(estado == "built" for _, estado in novos):
                return True
            if novos and all(estado == "errored" for _, estado in novos):
                diz("O GitHub deu erro ao montar o site.")
                desde = max(b[0] for b in novos) + timedelta(seconds=1)
                break
    return False


def endereco(path):
    """Pedaço final do endereço da matéria (o nome do arquivo sem a data)."""
    return "/" + NAME_RE.match(os.path.basename(path)).group(4) + "/"


def ler_site(caminho):
    pedido = urllib.request.Request(SITE + caminho, headers={"User-Agent": "robo-do-site"})
    with urllib.request.urlopen(pedido, timeout=20) as resposta:
        return resposta.read().decode("utf-8", "replace")


def fora_do_ar(materias, minutos=5):
    """Confere no mapa do site quais matérias ainda não aparecem."""
    limite = agora() + timedelta(minutes=minutos)
    while True:
        try:
            mapa = urllib.parse.unquote(ler_site("/sitemap.xml")).lower()
            faltam = [m for m in materias if endereco(m[2]).lower() not in mapa]
        except OSError as erro:
            print("Aviso: o site não respondeu:", erro)
            faltam = materias
        if not faltam or agora() >= limite:
            return faltam
        time.sleep(5)


def avisar(materias):
    """Abre um aviso em Issues, que chega por e-mail. Não repete se já houver um aberto."""
    repo = os.environ["REPO"]
    r = gh(f"repos/{repo}/issues?state=open&per_page=100")
    if r.returncode == 0 and any(i["title"] == TITULO_AVISO for i in json.loads(r.stdout or "[]")):
        return
    corpo = "\n".join([
        f"@{os.environ['DONO']}, passou da hora e estas matérias ainda não apareceram no site:", "",
        *[f"- {fmt(m[1])}: {m[0]}" for m in materias], "",
        "O robô tentou 3 vezes. Pra tentar de novo: **Actions** > **Publicar Matérias Agendadas** > "
        "**Run workflow**, com a primeira caixa marcada. Depois feche este aviso.",
    ])
    gh("-X", "POST", f"repos/{repo}/issues", "-f", f"title={TITULO_AVISO}", "-f", f"body={corpo}")


def publicar(vencidas):
    """Põe as vencidas no ar e confere. Devolve as que não entraram."""
    for m in vencidas:
        diz(f"Na hora: **{m[0]}** (marcada pra {fmt(m[1])}).")
    montou = atualizar_site(hora_do_pedido(vencidas[-1]))
    faltam = fora_do_ar(vencidas, minutos=1 if montou else 0)
    if faltam and montou:
        diz("O site atualizou sem a matéria; pedindo de novo.")
        montou = atualizar_site(agora())
        faltam = fora_do_ar(vencidas, minutos=5 if montou else 0)
    if faltam:
        diz("Fora do ar depois da hora: " + "; ".join(m[0] for m in faltam))
        avisar(faltam)
    else:
        diz("No ar e conferido.")
    return faltam


def esperar_ate(quando):
    while (falta := (quando - agora()).total_seconds()) > 0:
        time.sleep(min(falta, 300))


def cuidar_da_agenda():
    inicio = agora()
    if os.environ.get("ESPERAR") == "true":
        # Quem segura os 30 min é o ambiente "espera". Se ele estiver sem o tempo configurado, espera aqui mesmo.
        pedido = datetime.fromtimestamp(int(os.environ.get("PEDIDO_EM") or time.time()), UTC)
        if inicio - pedido < ESPERA - timedelta(minutes=1):
            diz('O ambiente "espera" está sem o tempo de 30 min; esperando por aqui.')
            esperar_ate(pedido + ESPERA)

    if os.environ.get("FORCAR") == "true":
        if not atualizar_site(agora()):
            sys.exit("O site não atualizou.")
        diz("Site atualizado a pedido.")

    posts = load_posts()
    corte = ultimo_build_ok()
    falhou = False
    while True:
        acao, alvo = decidir(posts, corte, agora())
        if acao == "publicar":
            falhou = bool(publicar(alvo)) or falhou
            corte = hora_do_pedido(alvo[-1])
        elif acao == "nada":
            diz("Nenhuma matéria agendada.")
            break
        elif acao == "esperar" or agora() - inicio > RODADA_MAX:
            diz(f"Próxima: **{alvo[0]}**, {fmt(alvo[1])}. Volto a olhar daqui a pouco.")
            chamar_rodada(esperar=acao == "esperar", continuacao=True)
            break
        else:
            diz(f"De prontidão pra **{alvo[0]}**, {fmt(alvo[1])}.")
            esperar_ate(hora_do_pedido(alvo))
    if falhou:
        sys.exit(1)   # a rodada fica vermelha e o horário automático tenta de novo depois


def main():
    if os.environ.get("EVENTO") == "workflow_dispatch":
        cuidar_da_agenda()
        return
    acao, _ = decidir(load_posts(), ultimo_build_ok(), agora())
    if acao == "nada":
        diz("Nenhuma matéria agendada.")
    else:
        # Mudança na matéria derruba a rodada que está esperando; o horário automático só entra na fila.
        chamar_rodada(continuacao=os.environ.get("EVENTO") == "schedule")
        diz("Agenda relida: rodada nova chamada.")


# ---- SÓ NO ENSAIO: não abre aviso e, no lugar do mapa, vê quando a página inicial do site muda de versão
def _versao():
    return re.search(r"\?v=(\d+)", ler_site("/")).group(1)


def avisar(materias):
    diz("(ensaio) abriria aviso")


def fora_do_ar(materias, minutos=5):
    limite = agora() + timedelta(minutes=minutos)
    T = materias[-1][1]
    while agora() < limite:
        v = _versao()
        if int(v) >= int(T.timestamp()):
            diz(f"(ensaio) RODADA relogio_do_site={int(v) - int(T.timestamp()):+d}s no_ar={(agora() - T).total_seconds():+.0f}s")
            return []
        time.sleep(2)
    return materias


if __name__ == "__main__":
    main()
