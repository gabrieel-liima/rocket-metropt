"""Preenche o template da apresentação final com os resultados da Equipe Rocket.

Uso: python ferramentas/preenche_slides.py <template.pptx> <saida.pptx>
Os números vêm dos arquivos de resultados (conferidos no texto do RELATORIO_GENERALIZACAO.md).
"""
import copy
import sys
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

RAIZ = Path(__file__).resolve().parents[1]
FIG = RAIZ / "resultados" / "slides"
prs = Presentation(sys.argv[1])
S = list(prs.slides)


def sh(slide, sid):
    for s in slide.shapes:
        if s.shape_id == sid:
            return s
    raise KeyError(sid)


def put(shape, linhas, italic=False):
    """Troca o texto mantendo a formatação do primeiro trecho; uma linha por parágrafo."""
    if isinstance(linhas, str):
        linhas = [linhas]
    tf = shape.text_frame
    p0 = tf.paragraphs[0]
    for p in tf.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    for r in p0.runs[1:]:
        r._r.getparent().remove(r._r)
    modelo = copy.deepcopy(p0._p)
    p0.runs[0].text = linhas[0]
    p0.runs[0].font.italic = italic
    ant = p0._p
    for t in linhas[1:]:
        novo = copy.deepcopy(modelo)
        ant.addnext(novo)
        ant = novo
        from pptx.text.text import _Paragraph
        par = _Paragraph(novo, p0._parent)
        par.runs[0].text = t
        par.runs[0].font.italic = italic


def apresenta_em_branco(slide):
    s = sh(slide, 5)
    run = s.text_frame.paragraphs[0].runs[1]
    run.text = "Apresenta: "


def cel(tab, i, j, texto):
    c = tab.cell(i, j)
    p = c.text_frame.paragraphs[0]
    for r in p.runs[1:]:
        r._r.getparent().remove(r._r)
    p.runs[0].text = texto
    p.runs[0].font.italic = False


def remover(slide, ids):
    for sid in ids:
        e = sh(slide, sid)._element
        e.getparent().remove(e)


def figura(slide, arquivo, x, y, w, h, descricao):
    pic = slide.shapes.add_picture(str(FIG / arquivo), Inches(x), Inches(y), Inches(w), Inches(h))
    pic._element.nvPicPr.cNvPr.set("descr", descricao)
    return pic


def notas(slide, texto):
    slide.notes_slide.notes_text_frame.text = texto


# ---- slide 2: capa
s = S[1]
put(sh(s, 3), "Equipe Rocket")
put(sh(s, 4), "Trilha difícil — MetroPT-3 (compressor de ar do Metrô do Porto)")
put(sh(s, 7), "Gabriel Vitorio Lima e Lima")
put(sh(s, 10), "Danilo Cunha")
put(sh(s, 13), "James Sousa")
remover(s, [14, 15, 16])                       # o grupo tem 3 integrantes: o 4º cartão sai inteiro
notas(s, "Capa. Equipe Rocket, trilha difícil: MetroPT-3, o compressor de ar de um trem do Metrô do Porto, "
         "uma leitura a cada ~10 s de fevereiro a agosto de 2020. A falha é vazamento de ar.")

# ---- slide 3: problema e decisão
s = S[2]
apresenta_em_branco(s)
put(sh(s, 8), "MetroPT-3: compressor de ar do metrô. Falha = vazamento de ar (4 intervalos documentados)")
put(sh(s, 10), "Detecção de anomalias: Isolation Forest, que aprende só o normal")
put(sh(s, 12), "Só 2 eventos de falha no treino: um classificador só reconhece o que já viu e não existe antes da 1ª falha")
put(sh(s, 15), "1,25%")
put(sh(s, 16), "das janelas do treino são falha: 371 em 29.571, vindas de só 2 eventos")
notas(s, "Problema. O CSV não tem rótulo: ele vem de 4 intervalos de vazamento documentados, 2 no treino, 1 no teste "
         "público, 1 no privado. O número que decidiu: 1,25% das janelas são falha, mas de só 2 eventos. Com 2 "
         "eventos, um classificador decora a falha que viu; por isso escolhemos detecção de anomalias, que aprende "
         "o normal. (Aula 1, seção 9; aula 4, seção 8.)")

# ---- slide 4: pipeline
s = S[3]
apresenta_em_branco(s)
put(sh(s, 10), "UCI 791; treino até 04/06, público 05–30/06, privado de 01/07")
put(sh(s, 15), "Sem interpolar nem bfill; buracos marcados; padronização só com o treino")
put(sh(s, 20), "60 leituras (~10 min), passo 30, rótulo \"qualquer\"")
put(sh(s, 25), "84: 7 sensores × 12 (tempo e frequência)")
put(sh(s, 30), "Isolation Forest, 300 árvores, só janelas normais")
put(sh(s, 34), "Quantil 99,9% dos normais do treino + 3 de 4 janelas")
put(sh(s, 37), "$ python pipeline.py --config config/rocket.yaml --etapa tudo")
notas(s, "Pipeline. Um comando faz tudo: baixa os dados, divide por data, janela, extrai 84 características, treina, "
         "congela, avalia nos testes e explica. Versões fixadas; reproduzido do zero no Colab com os mesmos scores "
         "(diferença máxima 1e-16). Nada usa o futuro: janelas causais, divisão temporal, normalização só com o treino.")

# ---- slide 5: por que esses métodos
s = S[4]
apresenta_em_branco(s)
tab = [x for x in s.shapes if x.has_table][0].table
linhas = [
    ("60 leituras (~10 min), passo 30", "Janelamento oficial: ids comparáveis", "Janela centrada (usa o futuro)"),
    ("84: 7 sensores × 12", "Iguais às do curso; reproduzem as referências", "Sem 16 suspeitas e sem nível do óleo: pioraram no teste"),
    ("Isolation Forest", "Melhor no pior bloco: 0,19 contra 0,01 do RF", "Random Forest (não existe antes da 1ª falha); combinado (3× mais alarmes falsos)"),
    ("Quantil 99,9% + 3 de 4", "Só com o treino; ~1 episódio falso a cada 4 dias na validação", "Sem dias atípicos / sem persistência: só diagnóstico, após o teste"),
    ("Walk-forward, 2 blocos, 5 sementes, reponderado para 1%", "1 bloco por evento; folga de 1 janela", "Sorteio: 95,8% das janelas contaminadas"),
]
for i, (a, b, c) in enumerate(linhas, start=1):
    cel(tab, i, 1, a); cel(tab, i, 2, b); cel(tab, i, 3, c)
notas(s, "Métodos. O critério foi escrito antes de ver resultados: melhor nota no PIOR bloco da validação. O Random "
         "Forest vence em maio (0,89), mas em abril não existe, porque não há falha antes; o Isolation Forest vence "
         "pelo pior bloco. Empatou com o combinado e ganhou no desempate: menos alarmes falsos por dia (0,9 contra 3).")

# ---- slide 6: resultados
s = S[5]
apresenta_em_branco(s)
tab = [x for x in s.shapes if x.has_table][0].table
cel(tab, 3, 0, "Validação (nossa, walk-forward)")
# o aviso do professor pede matriz, acurácia e AUC: ROC-AUC (secundária) e acurácia visíveis na tabela
tr_modelo = tab._tbl.tr_lst[5]
for _ in range(2):
    tr_modelo.addnext(copy.deepcopy(tr_modelo))
cel(tab, 6, 0, "ROC-AUC (secundária)")
cel(tab, 6, 1, "0,998 (púb.) · 0,983 (priv.)")
cel(tab, 7, 0, "Acurácia no limiar")
cel(tab, 7, 1, "0,9065 · 0,9962 = \"sempre normal\" (0,9067 · 0,9962)")
quadro = [x for x in s.shapes if x.has_table][0]
alt_linha = Inches(0.38)
for r in tab.rows:
    r.height = alt_linha
quadro.height = alt_linha * len(tab.rows)
tab.rows[7].height = Inches(0.56)
cel(tab, 0, 1, "PR-AUC (1 evento/teste)")
cel(tab, 1, 1, "0,285")
cel(tab, 2, 1, "0,956")
cel(tab, 3, 1, "0,30 (maio) · 0,19 (abril)*")
cel(tab, 4, 1, "0,093 (púb.) · 0,004 (priv.)")
cel(tab, 5, 1, "0,432 (púb.) · 0,062 (priv.)")
put(sh(s, 8), "Walk-forward, 2 blocos, folga de 1 janela: 0% contaminadas. *Reponderada para 1%")
remover(s, [9, 10])
figura(s, "slide6_matrizes_confusao.png", 6.4, 2.55, 6.35, 4.2,
       "Matrizes de confusão no limiar congelado: público VN 5624, FP 1, FN 579, VP 0; privado VN 14729, FP 0, FN 56, VP 0")
notas(s, "Resultados. Na ordenação, o modelo vai muito bem: 0,285 no privado, 75 vezes o acaso (0,004) e 4,6 vezes o "
         "Random Forest do professor (0,062). Tudo em 1 evento por teste. Mas no limiar congelado não houve nenhum "
         "alarme nos eventos: a acurácia ficou igual à de 'sempre normal'. Teste avaliado uma única vez, depois de "
         "congelar o modelo, com hashes no log. A métrica principal é a PR-AUC, porque com 0,38% de falhas a ROC-AUC "
         "e a acurácia ficam altas sem dizer muito: ROC-AUC 0,983 no privado, e acurácia 0,9962, igual à de dizer "
         "sempre 'normal'.")

# ---- slide 7: generalização
s = S[6]
apresenta_em_branco(s)
remover(s, [6, 7, 8, 9, 10, 11, 12, 13, 14])   # os cartões de número viram a figura local x honesto
figura(s, "slide7_local_x_honesto.png", 0.55, 2.55, 6.65, 2.5,
       "PR-AUC reponderada para 1%: validação abril 0,19 e maio 0,30; teste público 0,71 e privado 0,50; alarme nos eventos de teste: não")
put(sh(s, 17), ["F3: dias atípicos do treino inflaram o limiar; sem eles, detectaria com 9–16 h de atraso.",
               "F4: isso não explica (score máx. 0,6225 < 0,628, o limiar sem dias atípicos). Hipótese: o "
               "vazamento de julho afasta menos o compressor do normal"])
put(sh(s, 20), ["Sem as 16 \"suspeitas\" de atalho → privado 0,285 → 0,172: eram sinal",
                "Sem o nível do óleo → 0,247: não era atalho (aula 5, seção 15)",
                "Limiar sem dias atípicos / sem persistência (após o teste) → F3 com 9–16 h de atraso; F4 continua sem alarme"])
notas(s, "Generalização. A ordenação se manteve no evento novo (0,50 reponderado, contra 0,19–0,30 na validação), "
         "mas a decisão falhou: o limiar congelado não disparou no F3 nem no F4. São duas explicações diferentes. "
         "F3: o limiar foi inflado por dias atípicos do treino; sem eles (teste feito depois, declarado), o F3 seria "
         "detectado com 9 a 16 h de atraso. F4: isso não explica, porque o score máximo do F4 (0,6225) fica abaixo "
         "até do limiar sem dias atípicos (0,628). Para o F4, a hipótese é que o vazamento de julho afasta menos o "
         "compressor do normal. As variantes 'sem atalho' pioraram.")

# ---- slide 8: explicabilidade
s = S[7]
apresenta_em_branco(s)
for x in s.shapes:   # título do template diz "disparou", mas esta janela não disparou: texto honesto
    if x.has_text_frame and x.text_frame.text.startswith("Explicabilidade"):
        x.text_frame.paragraphs[0].runs[0].text = "Explicabilidade: por que esta janela é suspeita"
        for r in x.text_frame.paragraphs[0].runs[1:]:
            r._r.getparent().remove(r._r)
remover(s, [6, 7])
figura(s, "slide8_corrente_motor.png", 0.55, 2.55, 6.6, 4.2,
       "Corrente do motor nas 3 h até a janela: normal liga e desliga (6% em carga, 5 partidas); no F4 fica acima de 5 A o tempo todo (100%, 2 partidas)")
put(sh(s, 10), "15/07 17:44, a mais suspeita do F4: score 0,622 < limiar 0,638 (não alarmou); real: falha")
put(sh(s, 12), "Centroide espectral do óleo (z 9,4), do TP3 (5,6) e dos reservatórios (5,4)")
put(sh(s, 14), "Sim: 100% em carga, 2 partidas em 2 h (normal: 6%, 5)")
for sid in (15, 16):   # o campo "físico" ficou com 1 linha: sobe o bloco da sanidade, que agora tem 2
    sh(s, sid).top -= Inches(0.35)
put(sh(s, 16), "RF passa (0,898 → 0,007); IF \"lixo\" quase empata (0,272): o IF mostra o extremo; "
               "quem sustenta é o teste físico")
notas(s, "Explicabilidade. Atenção: esta janela NÃO disparou (score 0,622, abaixo do limiar 0,638); é a mais suspeita do F4. A janela de maior score no F4: as características mais afastadas do normal são os "
         "centroides espectrais do óleo, do TP3 e dos reservatórios. Na figura, o porquê: num vazamento o compressor "
         "fica em carga o tempo todo, sem o liga-desliga, e os sinais perdem a oscilação lenta. Os z-scores não usam "
         "rótulo; se sustentam pelo teste físico. Teste de sanidade da aula: o Random Forest passa; no Isolation "
         "Forest, um detector 'lixo' quase empata, então a importância descreve o que é extremo nos dados. Relatamos. "
         "Se perguntarem se a explicação vale: o Isolation Forest aponta o que é extremo nos dados; quem sustenta a "
         "explicação é o teste físico: 100% do tempo em carga e 2 partidas em 2 h, contra 6% e 5 partidas numa "
         "janela normal. Um vazamento faz exatamente isso: o compressor não consegue encher e não desliga.")

# ---- slide 9: encerramento
s = S[8]
put(sh(s, 4), "O detector ordenou bem a falha nova de julho (PR-AUC 0,285, 75× o acaso, em 1 evento), "
              "mas o limiar fixo do treino não disparou: ordenar e decidir são dois problemas")
put(sh(s, 7), "Código e textos com apoio de IA, conferidos etapa a etapa; ela errou: ranks do combinado usavam o futuro (0,744 → 0,477), pego na revisão")
put(sh(s, 10), ["Recalibrar o limiar com referência recente e sem dias atípicos; PSI só nas janelas normais",
                "github.com/gabrieel-liima/rocket-metropt"])
notas(s, "Encerramento. A frase: ordenar bem não basta, o limiar também precisa generalizar. Uso de IA declarado no "
         "README e em cada commit; o erro dela que pegamos foi um vazamento do futuro no modelo combinado. Próximo "
         "passo: recalibrar o limiar. Perguntas.")

# ---- slide 1 (instruções) sai
lista = prs.slides._sldIdLst
primeiro = list(lista)[0]
prs.part.drop_rel(primeiro.rId)
lista.remove(primeiro)
prs.save(sys.argv[2])
print("ok", sys.argv[2])
