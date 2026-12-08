# %% CONVERSÃO E AUDITORIA DE ARTIGO LATEX -> PDF
# Execute todo este código em uma célula do Jupyter/VS Code.
# Requisito: MiKTeX ou TeX Live instalado, com pdflatex disponível no PATH.
# Auditoria opcional do PDF: %pip install pymupdf (em outra célula).

import os
import shutil
import subprocess
from pathlib import Path
from time import perf_counter

# ==========================================================
# 1. CONFIGURAÇÕES — altere aqui para outros artigos
# ==========================================================

if "__file__" in globals():
    PASTA_TEX = Path(__file__).resolve().parent
else:
    PASTA_TEX = Path.cwd()
    if (PASTA_TEX / "texto" / "converter_latex_pdf.py").is_file():
        PASTA_TEX = PASTA_TEX / "texto"

ARQUIVO_TEX = PASTA_TEX / "Artigo_PSI.tex"
# Exemplo: Path(r"C:\Users\DESKTOP\Documents\artigo.tex").resolve()

COMPILADOR = "pdflatex"
NUM_COMPILACOES = 2
TIMEOUT = 180                 # segundos por compilação
LIMITE_PAGINAS = 20           # use None se não houver limite
MARGEM_ESQUERDA_CM = 3
MARGEM_DIREITA_CM = 2
TOLERANCIA_PT = 2             # tolerância para pequenas diferenças de fonte
AUDITAR_PDF = True
MOSTRAR_PREVIA = True         # primeira página no notebook (requer PyMuPDF)
ABRIR_PDF = False             # True para abrir no leitor padrão do Windows

# ==========================================================
# 2. VERIFICAR ARQUIVOS E COMPILADOR
# ==========================================================

if not ARQUIVO_TEX.is_file():
    raise FileNotFoundError(f"Arquivo LaTeX não encontrado: {ARQUIVO_TEX}")

executavel = shutil.which(COMPILADOR)
if executavel is None:
    raise RuntimeError("pdflatex não encontrado. Instale o MiKTeX/TeX Live e verifique o PATH.")

pasta = ARQUIVO_TEX.parent
arquivo_pdf = ARQUIVO_TEX.with_suffix(".pdf")
arquivo_log = ARQUIVO_TEX.with_suffix(".log")

print("ARTIGO:", ARQUIVO_TEX.name)
print("PASTA:", pasta)
print("COMPILADOR:", executavel)
print("-" * 60)

# ==========================================================
# 3. COMPILAR — sem perguntas interativas do LaTeX
# ==========================================================

inicio = perf_counter()
comando = [
    executavel,
    "-interaction=nonstopmode",
    "-halt-on-error",
    "-file-line-error",
    "-no-shell-escape",
    ARQUIVO_TEX.name,
]

# Os gráficos e outros arquivos são buscados a partir da pasta do .tex.
# Configure a instalação automática de pacotes no MiKTeX antes de executar.
for rodada in range(NUM_COMPILACOES):
    print(f"Compilação {rodada + 1}/{NUM_COMPILACOES}...", flush=True)
    try:
        resultado = subprocess.run(
            comando, cwd=pasta, capture_output=True,
            text=True, errors="replace", timeout=TIMEOUT
        )
    except subprocess.TimeoutExpired as erro:
        saida = erro.stdout or ""
        if isinstance(saida, bytes):
            saida = saida.decode(errors="replace")
        print(saida[-4000:])
        raise RuntimeError(
            "Tempo limite excedido. Confira se o MiKTeX está baixando pacotes "
            "ou aguardando uma janela de confirmação."
        ) from erro

    if resultado.returncode != 0:
        print(resultado.stdout[-6000:])
        print(resultado.stderr[-2000:])
        raise RuntimeError(f"Falha na compilação. Consulte: {arquivo_log}")

    print("  OK")

if not arquivo_pdf.is_file():
    raise FileNotFoundError("A compilação terminou, mas o PDF não foi encontrado.")

print(f"\nPDF gerado em {perf_counter() - inicio:.1f} segundos.")
print(arquivo_pdf)

# ==========================================================
# 4. AUDITORIA DO LOG LATEX
# ==========================================================

print("\n" + "=" * 60)
print("AUDITORIA DA COMPILAÇÃO")
print("=" * 60)

if arquivo_log.is_file():
    linhas = arquivo_log.read_text(encoding="utf-8", errors="replace").splitlines()
    avisos = {
        "Excesso horizontal (Overfull hbox)": [l for l in linhas if "Overfull \\hbox" in l],
        "Excesso vertical (Overfull vbox)": [l for l in linhas if "Overfull \\vbox" in l],
        "Espaçamento irregular (Underfull)": [l for l in linhas if "Underfull" in l],
        "Referências/citações não resolvidas": [l for l in linhas if "undefined" in l.lower() and ("reference" in l.lower() or "citation" in l.lower())],
        "Recompilação sugerida": [l for l in linhas if "rerun" in l.lower() and "warning" in l.lower()],
    }
    for categoria, ocorrencias in avisos.items():
        print(f"{categoria}: {len(ocorrencias)}")
        for linha in ocorrencias[:10]:
            print("  ", linha)
        if len(ocorrencias) > 10:
            print("  ... consulte o log completo.")
else:
    print("Log não encontrado; auditoria de compilação indisponível.")

# ==========================================================
# 5. AUDITORIA GEOMÉTRICA DO PDF (OPCIONAL)
# ==========================================================

# Confere texto extraível, imagens e traços vetoriais nas margens laterais.
# É uma triagem: caixas de fontes, ornamentos e elementos invisíveis podem
# produzir falsos positivos; não substitui revisão visual de todas as páginas.
if AUDITAR_PDF or MOSTRAR_PREVIA:
    try:
        import pymupdf as fitz
    except ImportError:
        fitz = None
        print("\nPara auditar páginas/margens e ver a prévia: %pip install pymupdf")

    if fitz is not None:
        with fitz.open(arquivo_pdf) as pdf:
            if AUDITAR_PDF:
                print("\n" + "=" * 60)
                print("AUDITORIA DO PDF")
                print("=" * 60)
                print(f"Páginas: {len(pdf)}")
                if LIMITE_PAGINAS is not None:
                    excesso = len(pdf) - LIMITE_PAGINAS
                    print(f"Limite de {LIMITE_PAGINAS}: " + (f"excedido em {excesso} página(s)" if excesso > 0 else "respeitado"))

                pt_cm = 72 / 2.54
                problemas = []
                for numero, pagina in enumerate(pdf, 1):
                    # Coordenadas de extração referem-se à página sem rotação.
                    if pagina.rotation != 0:
                        print(f"Página {numero}: rotacionada; revisar manualmente.")
                        continue
                    largura, altura = pagina.rect.width, pagina.rect.height
                    if abs(largura - 21 * pt_cm) > 2 or abs(altura - 29.7 * pt_cm) > 2:
                        print(f"Página {numero}: dimensões diferentes de A4.")
                    esquerda = MARGEM_ESQUERDA_CM * pt_cm
                    direita = largura - MARGEM_DIREITA_CM * pt_cm
                    elementos = []
                    for palavra in pagina.get_text("words"):
                        elementos.append((fitz.Rect(palavra[:4]), f"texto: {palavra[4]}"))
                    for imagem in pagina.get_image_info():
                        elementos.append((fitz.Rect(imagem["bbox"]), "imagem"))
                    for desenho in pagina.get_drawings():
                        elementos.append((fitz.Rect(desenho["rect"]), "traço vetorial"))
                    for caixa, tipo in elementos:
                        excesso_esq = esquerda - caixa.x0
                        excesso_dir = caixa.x1 - direita
                        if max(excesso_esq, excesso_dir) > TOLERANCIA_PT:
                            lado = "direita" if excesso_dir >= excesso_esq else "esquerda"
                            excesso_cm = max(excesso_esq, excesso_dir) / pt_cm
                            problemas.append((numero, lado, excesso_cm, tipo))

                if problemas:
                    paginas = sorted({item[0] for item in problemas})
                    print("Possíveis extrapolações nas páginas:", paginas)
                    for numero, lado, excesso, tipo in problemas[:25]:
                        print(f"  p. {numero} | {lado} | {excesso:.2f} cm | {tipo}")
                    if len(problemas) > 25:
                        print(f"  ... {len(problemas)} ocorrências no total.")
                else:
                    print("Nenhuma extrapolação lateral detectada pela triagem geométrica.")

            if MOSTRAR_PREVIA and len(pdf):
                try:
                    from IPython.display import display, Image
                    pix = pdf[0].get_pixmap(matrix=fitz.Matrix(1.2, 1.2), alpha=False)
                    display(Image(data=pix.tobytes("png")))
                except ImportError:
                    print("Prévia disponível em um notebook com IPython.")

# ==========================================================
# 6. RESULTADO E ABERTURA DO DOCUMENTO
# ==========================================================

print("\nArquivo final:", arquivo_pdf)
print(f"Tamanho: {arquivo_pdf.stat().st_size / 1024:.1f} KB")
print("Revise visualmente tabelas, gráficos, equações e quebras de página.")
print("O script não modifica o .tex nem reduz páginas automaticamente.")

if ABRIR_PDF:
    if os.name == "nt":
        os.startfile(str(arquivo_pdf))
    else:
        print("Abra o PDF no leitor de sua preferência.")

# %%
