# 12 — Reference materials (reviewed November 2026)

These upstream references inform the defaults. Standards and API contracts evolve: check live docs before making version-specific assumptions.

## Python and packaging

- Python PEP 8: https://peps.python.org/pep-0008/
- Python PEP 257 (docstrings): https://peps.python.org/pep-0257/
- Python typing: https://docs.python.org/3/library/typing.html
- Packaging `pyproject.toml`: https://packaging.python.org/en/latest/guides/writing-pyproject-toml/
- `src/` vs flat layout: https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/
- pytest good practices: https://docs.pytest.org/en/stable/explanation/goodpractices.html
- Ruff configuration: https://docs.astral.sh/ruff/configuration/
- uv workflows: https://docs.astral.sh/uv/guides/projects/
- uv lock/sync: https://docs.astral.sh/uv/concepts/projects/sync/
- uv GitHub Actions: https://docs.astral.sh/uv/guides/integration/github/
- Python security guidance: https://docs.python.org/3/library/security_warnings.html

## GitHub and supply chain

- Secure GitHub Actions: https://docs.github.com/en/actions/reference/security/secure-use
- Rulesets: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets
- Available rules: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets
- REST API versions: https://docs.github.com/en/rest/about-the-rest-api/api-versions
- REST API issues: https://docs.github.com/en/rest/issues/issues
- REST API pull requests: https://docs.github.com/en/rest/pulls/pulls
- REST PR reviews: https://docs.github.com/en/rest/pulls/reviews
- GitHub token authentication: https://docs.github.com/en/rest/authentication/authenticating-to-the-rest-api
- GitHub API best practices: https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api
- GitHub CLI manual: https://cli.github.com/manual/
- Dependabot options: https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference
- GitHub protected branches: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches
- Semantic Versioning: https://semver.org/
- Conventional Commits: https://www.conventionalcommits.org/en/v1.0.0/

## Note on action pin versions

The sample CI uses concrete GitHub Actions commit references verified against publicly available action references at creation. SHA pins are intentionally not floating; review and upgrade them routinely using verified upstream release/tag commits rather than copying unreviewed internet snippets.

## AI-specific repository context

- Cursor rules: https://cursor.com/docs/rules
- Claude Code repository context: https://support.claude.com/en/articles/14553240-give-claude-context-claude-md-and-better-prompts
- Gemini CLI GEMINI.md: https://geminicli.com/docs/cli/gemini-md/
- GitHub Copilot repository instructions: https://docs.github.com/en/copilot/how-tos/copilot-in-your-ide/customize-copilot/configure-custom-instructions/add-repository-instructions-in-your-ide
