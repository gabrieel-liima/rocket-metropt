# Etapa 5 — limiar, desempate e congelamento

Prompt principal (resumo):
> Limiar = quantil 99,9% dos scores normais de referência (Isolation Forest: no ajuste; Random Forest:
> out-of-bag), com persistência de 3 das últimas 4 janelas. Meça alarmes falsos por dia nos blocos A e B
> (5 sementes) e aplique o desempate do CRITERIO.md. Depois treine o vencedor e as suas duas variantes
> com todo o treino oficial e grave modelos, limiares e hashes em CONGELADO.json, sem ler os testes.

Verificação: oob_score=True não muda as previsões (diferença 2e-16); no bloco B o combinado é idêntico
ao Isolation Forest (erro de arredondamento encontrado e corrigido); o vencedor é recalculado a partir
dos arquivos gravados das etapas 3 a 5.
