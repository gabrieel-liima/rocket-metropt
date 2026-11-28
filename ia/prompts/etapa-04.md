# Etapa 4 — diagnóstico das características suspeitas (antes de congelar)

Prompt principal (resumo):
> Implemente a regra do CRITERIO.md v3: importância por permutação (queda da PR-AUC, 5 repetições,
> semente 42) do Isolation Forest nos blocos A e B e do Random Forest no bloco A; PSI semanal de cada
> característica contra as janelas normais do ajuste, com o teto = maior PSI semanal dentro do ajuste;
> suspeita = top 10, queda > 2 desvios e deriva acima do teto; remova também as quase cópias
> (|correlação| > 0,95). Meça as duas variantes pelo mesmo walk-forward e liste, para cada suspeita, o
> número que a tornou suspeita.

Verificação: regra (092f54a) e código (426bd0b) registrados antes de rodar; refatoração do walk-forward
conferida contra 53ccdc1; tabelas por modelo e bloco em resultados/etapa4_diagnostico/.
