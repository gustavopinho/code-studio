---
description: Imports requirements from Jira, Azure DevOps, GitHub, GitLab or documents into the project's input/
argument-hint: <project> <jira|azure|github|gitlab|file> <ids/paths | --jql ... | --wiql ... | --label ...>
---
Run `python studio.py import $ARGUMENTS`. A missing token/configuration → say exactly which environment variable
(JIRA_TOKEN, AZURE_DEVOPS_PAT, GITLAB_TOKEN) or `config.json` key is missing (template in `config.example.json`) and
stop; never ask for the token in the chat nor write it to a file. List the generated files and suggest `/requirements <project>`.
