"""
Vigia dos robôs do site (veja .github/workflows/vigia-dos-robos.yml).

Impede que o GitHub desligue os robôs agendados depois de 60 dias sem mudança no repositório
e avisa em Issues quando algum robô falha ou para de rodar.
"""
import base64
import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

BRT = ZoneInfo("America/Sao_Paulo")
UTC = timezone.utc

DIAS_PARADO = 30          # o limite do GitHub é 60; com 30 sobram várias tentativas antes dele
STATUS = ".github/status-robos.md"
TITULO = "Robô do site precisa de atenção"

# Quanto tempo cada robô pode ficar sem uma execução boa antes de virar aviso (em horas).
# Robô agendado que não está na lista usa o padrão.
LIMITE_HORAS = {
    "supabase-keepalive.yml": 48,
    "publicar_agendadas.yml": 48,
    "check-affiliate-links.yml": 24 * 10,
    "vigia-dos-robos.yml": None,   # ele mesmo
}
PADRAO_HORAS = 24 * 10


def gh(*args, entrada=None):
    return subprocess.run(["gh", "api", *args], capture_output=True, text=True, input=entrada)


def gh_json(caminho):
    r = gh(caminho)
    if r.returncode != 0:
        raise RuntimeError(f"{caminho}: {(r.stderr or r.stdout).strip()}")
    return json.loads(r.stdout or "null")


def ts(texto):
    return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def tem_agenda(texto):
    """True se o robô roda por horário (tem 'schedule:' com um 'cron:')."""
    return bool(re.search(r"^\s+schedule:\s*$", texto, re.M) and re.search(r"^\s*-\s*cron:", texto, re.M))


def robos_agendados(pasta=".github/workflows"):
    achados = []
    for caminho in sorted(glob.glob(f"{pasta}/*.yml") + glob.glob(f"{pasta}/*.yaml")):
        with open(caminho, encoding="utf-8") as f:
            if tem_agenda(f.read()):
                achados.append(os.path.basename(caminho))
    return achados


def avaliar(arquivo, estado, ultima_boa, religado_agora, agora, desde=None):
    """Devolve o texto do problema, ou None se está tudo certo.

    desde = quando o robô foi criado; robô novo ganha o prazo inteiro antes do aviso.
    """
    if estado == "disabled_manually":
        return None
    limite = LIMITE_HORAS.get(arquivo, PADRAO_HORAS)
    if limite is None or religado_agora:
        return None
    referencia = max([d for d in (ultima_boa, desde) if d], default=None)
    if referencia is None:
        return "nunca rodou com sucesso"
    horas = (agora - referencia).total_seconds() / 3600
    if horas > limite:
        return f"sem nenhuma execução boa há {int(horas // 24)} dias"
    return None


def precisa_sinal(ultimo_commit, agora):
    return (agora - ultimo_commit).total_seconds() / 86400 >= DIAS_PARADO


def main():
    repo, ramo = os.environ["REPO"], os.environ["RAMO"]
    agora = datetime.now(UTC)
    linhas, problemas, erros = [], [], []

    no_github = {
        os.path.basename(w["path"]): w
        for w in gh_json(f"repos/{repo}/actions/workflows?per_page=100")["workflows"]
    }

    for arquivo in robos_agendados():
        w = no_github.get(arquivo)
        if not w:
            linhas.append(f"- {arquivo}: ainda não registrado no GitHub")
            continue
        nome, estado = w["name"], w["state"]
        religado = False
        if estado == "disabled_manually":
            linhas.append(f"- **{nome}**: desligado na mão, deixei como está")
        else:
            r = gh("-X", "PUT", f"repos/{repo}/actions/workflows/{w['id']}/enable")
            if r.returncode != 0:
                erros.append(f"não consegui renovar **{nome}**: {(r.stderr or r.stdout).strip()}")
            elif estado != "active":
                religado = True

        runs = gh_json(f"repos/{repo}/actions/workflows/{w['id']}/runs?status=success&per_page=1")["workflow_runs"]
        ultima = ts(runs[0]["created_at"]) if runs else None
        # created_at, e não updated_at: o updated_at muda a cada renovação aí em cima e esconderia um robô parado
        problema = avaliar(arquivo, estado, ultima, religado, agora, desde=data_iso(w.get("created_at")))
        if problema:
            problemas.append(f"**{nome}**: {problema}")
        if estado != "disabled_manually":
            quando = ultima.astimezone(BRT).strftime("%d/%m/%Y %H:%M") if ultima else "nenhuma"
            linhas.append(f"- **{nome}**: última execução boa em {quando}" + (" (religado agora)" if religado else ""))

    # O que o GitHub conta é mudança no repositório: garante uma antes de chegar perto dos 60 dias.
    ultimo = ts(gh_json(f"repos/{repo}/commits/{ramo}")["commit"]["committer"]["date"])
    dias = (agora - ultimo).days
    forcar = os.environ.get("TESTAR_SINAL") == "sim"
    if precisa_sinal(ultimo, agora) or forcar:
        texto = "\n".join([
            "# Robôs do site",
            "",
            f"Conferido em {agora.astimezone(BRT):%d/%m/%Y %H:%M} (Brasília) pelo Vigia dos Robôs.",
            "",
            *linhas, "",
        ])
        corpo = {
            "message": "Vigia dos Robôs: relatório de saúde dos robôs",
            "content": base64.b64encode(texto.encode()).decode(),
            "branch": ramo,
        }
        atual = gh(f"repos/{repo}/contents/{STATUS}?ref={ramo}")
        if atual.returncode == 0:
            corpo["sha"] = json.loads(atual.stdout)["sha"]
        r = gh("-X", "PUT", f"repos/{repo}/contents/{STATUS}", "--input", "-", entrada=json.dumps(corpo))
        if r.returncode == 0:
            linhas.append(f"- Repositório parado há {dias} dias: relatório salvo, contagem dos 60 dias zerada")
        else:
            erros.append(f"não consegui salvar o relatório que zera os 60 dias: {(r.stderr or r.stdout).strip()}")
    else:
        linhas.append(f"- Última mudança no repositório há {dias} dias: longe do limite de 60")

    if problemas or erros:
        avisar(repo, problemas + erros)

    saida = "\n".join(["## Vigia dos Robôs", "", *linhas, *[f"- ❌ {p}" for p in problemas + erros]])
    print(saida)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(saida + "\n")
    sys.exit(1 if erros else 0)


def data_iso(texto):
    """created_at de workflow vem com milissegundos ou fuso (2026-12-23T16:32:21.000Z)."""
    if not texto:
        return None
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).astimezone(UTC)


def avisar(repo, itens):
    """Abre um aviso em Issues, a não ser que já exista um igual aberto."""
    abertas = gh_json(f"repos/{repo}/issues?state=open&per_page=100")
    if any(i["title"] == TITULO for i in abertas):
        return
    dono = repo.split("/")[0]
    corpo = "\n".join([
        f"@{dono}, o Vigia dos Robôs achou isto:", "",
        *[f"- {i}" for i in itens], "",
        "Pra ver o motivo: aba **Actions**, clique no nome do robô e abra a última execução.", "",
        "Depois de resolver, feche este aviso.",
    ])
    gh("-X", "POST", f"repos/{repo}/issues", "-f", f"title={TITULO}", "-f", f"body={corpo}")


if __name__ == "__main__":
    main()
