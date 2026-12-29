---
name: "ourofx"
description: "Atalho de /xauusd. Ouro · XAUUSD: preço, média de 10 meses, juros reais, DXY, níveis e eventos."
argument-hint: "[vazio | exemplo]"
---

# /ourofx (atalho de /xauusd)

Carlos Veiga · @ocarlosveiga · Prompt responde. Agente trabalha.

Entrada recebida: $ARGUMENTS

Este é o atalho de `/xauusd`. Execute o agente **xauusd** do time Forex (presente OUROFX).

1. Se a entrada for `exemplo`, mostre `exemplos/xauusd-exemplo.md` e pare.
2. Delegue ao subagente `xauusd` (ferramenta de subagente/Task), passando a entrada recebida exatamente como veio. Se não puder delegar, leia `.claude/agents/xauusd.md` e siga você mesmo as instruções dele.
3. Garanta as regras do `CLAUDE.md`: todo número com fonte e horário de Brasília, `não encontrado` quando faltar dado, nunca chutar cotação, relatório salvo em `relatorios/` em Markdown e HTML.
4. Mostre o resultado do agente no chat, terminando com "O que observar a seguir" em 3 perguntas, a linha **Conteúdo educacional. Não é recomendação individual de investimento.** e a assinatura **Carlos Veiga · @ocarlosveiga · Prompt responde. Agente trabalha.**

Exemplo para testar: `/xauusd exemplo`
