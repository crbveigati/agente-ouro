# Presente OUROFX · O Leitor do Ouro · @ocarlosveiga

**Prompt responde. Agente trabalha.**

Este é o seu presente: o agente **xauusd** para o Claude Code. Ele monta o painel do ouro com preço, tendência pela média de 10 meses, juros reais dos EUA, DXY, níveis de atenção e os eventos que mexem com ele (CPI, FOMC, payroll).

Comandos: `/ourofx` e `/xauusd`.

## O que você precisa
- Computador Windows ou Mac.
- **Claude Code instalado** e uma conta paga do Claude (Pro ou superior), ou Claude Console com créditos.
- Internet.

## Como instalar e rodar em 3 passos
1. **Descompacte o zip.** Você vai ver a pasta `presente-ourofx`, com este `README.md` e a pasta oculta `.claude`. No Windows, para ver a `.claude`, marque **Exibir > Mostrar > Itens ocultos** no Explorador de Arquivos. No Mac, aperte **Cmd + Shift + .** no Finder.
2. **Abra o terminal dentro da pasta `presente-ourofx`** (no Windows 11: botão direito num espaço vazio da pasta > **Abrir no Terminal**) e digite:
   ```
   claude
   ```
   Se pedir login, entre na sua conta. Se aparecer "Not logged in", digite `/login`.
3. **Rode o agente:**
   ```
   /ourofx
   ```
   Para ver o exemplo pronto, com dados de amostra:
   ```
   /ourofx exemplo
   ```
   Quando ele pedir permissão para buscar na internet, rodar scripts ou criar arquivos, libere.

Outro jeito de rodar: `/xauusd`.

O agente mostra o relatório no terminal e salva em `relatorios/` em Markdown e HTML. Abra o `.html` com dois cliques para ver no navegador. Os números mudam com o mercado e com a data. Quando um dado não é encontrado, o agente escreve `não encontrado` e não inventa.

## Script de apoio
- `scripts/mercado.py` · busca cotações, indicadores e juros de mercado em fonte pública. Para conferir: `python scripts/mercado.py --teste`

Precisa de Python 3. Se não tiver, o agente busca os dados pela internet e faz a conta mostrando a fórmula.

A instalação do Claude Code está explicada em `INSTALACAO.md`.

O time completo tem 12 agentes de Forex e macro.

> Conteúdo educacional. Não é recomendação individual de investimento.

**Carlos Veiga · @ocarlosveiga · Prompt responde. Agente trabalha.**

## Licença

MIT. Veja LICENSE.
