# Claude Code plugin evals

From the repository root:

```sh
cd solution
claude plugin eval . --ablation with-without --scaffold --mocks off \
  --allow-tools 'mcp__plugin_never-say-it-twice_project-memory__*' Bash --no-publish
```

Three runs per case and arm give 24 agent sessions plus judge calls. For a smoke test append `--tag recall --tag scope --runs 1`. Record WITH, WITHOUT and their difference per case.

The scaffolds remove the generated Markdown after seeding. Recall and scope cases restrict the child to file reads and deny direct access to the memory directory. The recall indicator matches the hook’s formatted attribution.

The scaffolds create temporary Git projects and seed the real MCP server. Read tool access enables the folder scenarios. Grant the plugin tools so capture can succeed, and grant Bash so the guard can see an attempted command. The guard fixture primes the first violation without executing the command. The capture fixture seeds an unrelated decision. Run selected cases with repeated filters such as `--tag capture --tag recall`.

Compare the scored graders across arms. With-only indicators report tool invocation or evidence in the trace and do not contribute to the two-arm delta. The out-of-scope case expects both arms to describe the API server and identify the absence of an applicable dependency convention. Near-zero delta is desirable there. A capture claim in the final answer is self-reported.

A live run requires working model credentials. In particular, the Bash grant enables the OS sandbox, and the isolated HOME can prevent Bedrock credential_process authentication via ~/.aws/config. An authentication or sandbox startup failure yields no meaningful quality score. Results are Git-ignored.
