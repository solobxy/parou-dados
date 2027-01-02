# madebythumb.com/brain: which model to use

`facts.json` holds every fact on the page. `update.py` writes them into `sites/madebythumb/brain/index.html`. Never edit the page by hand.

1. Check each AI on its own pages. The answer has to come from a page you opened now, not from memory.
   - ChatGPT: https://help.openai.com/en/articles/20001354-choosing-a-model-in-chatgpt and https://help.openai.com/en/articles/6825453-chatgpt-release-notes
   - Claude: https://support.claude.com/en/articles/8664678-change-the-model-effort-and-thinking-settings, https://claude.com/changelog and https://platform.claude.com/docs/en/about-claude/models/choosing-a-model
   - Grok: https://grok.com/release-notes, https://docs.grok.com/developers/models, and for the free plan two recent pages by people who opened it
2. Change only what really changed: model names, what free and paid people get, the names of buttons, the order of steps.
3. Short, plain words. Say where to tap. No "best" without a page that says it. Treat the three AIs the same way.
4. Put today's date in `checked` only if all three were checked. If one couldn't be opened, leave its facts and the date as they are, and say so.
5. `python3 update.py`, then `python3 update.py --check`. Open the page at 390 px wide and press every option.
6. Commit as Dinis Sousa, in plain Portuguese, and push to `main`. The server takes it in a few minutes. Confirm on https://madebythumb.com/brain/?utm_source=teste-estatisticas

This repository is public. Paid packs never go in here.
