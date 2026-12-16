# LongStories for Hermes Agent

Create and edit AI videos up to 15 minutes long in your [LongStories](https://longstories.ai) account straight from Hermes Agent. Describe what you want in plain words: turn an idea, script, narration, or song into a video, continue a series with the same characters, edit individual shots, and export the finished video.

This plugin includes:

- **LongStories MCP connection** (`https://longstories.ai/api/mcp`) for reading, creating, and editing your projects.
- **The `longstories:longstories-video` skill** so Hermes knows how to plan, edit, and export videos properly.

## Install

```bash
hermes plugins install LongStories/hermes-plugin --enable
hermes mcp add longstories --url https://longstories.ai/api/mcp --auth oauth
```

The second command opens LongStories in your browser to sign in and set your spending limits. (Hermes plugins can't start OAuth login on their own, so skipping this step will return `401` errors.)

Once connected, start a new Hermes session or run `/reload mcp`.

## Requirements

You need a LongStories account. Eligible never-paid accounts can create one free 15s or 30s Pro 480p Video Story (watermarked, public, share-only); ongoing video creation and file downloads require a paid plan, and all paid usage bills to your account credits at regular website prices.

## Privacy and permissions

- **Hosted MCP server.** Tool calls go to `https://longstories.ai/api/mcp` under your account, and the tool list is loaded from the server when Hermes connects. Hermes stores and refreshes your OAuth tokens.
- **Data sent to your model.** Tool results (scripts, project data, and media links) are added to your chat context, which is sent to whatever model provider you use with Hermes.
- **Local files (fixed uploader).** `start_file_upload` returns structured upload fields (`uploadId`, `method`, `uploadUrl`, `headers`) and never returns shell commands. When you ask the agent to upload a file from your computer, it uses the bundled zero-dependency Python helper `skills/longstories-video/scripts/upload_file.py`, which treats the local file path, URL, and headers strictly as data (never shell input), validates that `uploadUrl` uses HTTPS on LongStories's allowed AWS S3 storage host (`remotionlambda-useast1-hz34hfca77.s3.us-east-1.amazonaws.com`), refuses redirects, and uploads only the file you asked to use.
- **Account access.** Tools can spend plan credits, publish to connected social accounts, delete videos, and change, pause, or cancel your plan. If you have a saved card on file, tools can also buy plans or credits (capped at $500 USD per 30 days).

## Spending limits and approvals

When you connect your account, you set a per-action and daily credit limit. Work within those limits runs normally; anything above them, along with saved-card purchases, social posts, and permanent deletes, requires your confirmation in chat first.

Because LongStories trusts the agent to pass along your chat confirmation, this plugin also marks the server `trust: untrusted`. Hermes will ask before running LongStories tools (allowing you to approve once, for the session, or always) and will block unapproved tools during unattended runs like cron jobs. Only choose "always" for tools you're comfortable running without a prompt.

If you want to turn off Hermes's tool prompts, add `trust: full` under `mcp_servers.longstories` in `~/.hermes/config.yaml`. Keep in mind that without them, only your spending limits and in-chat confirmations protect your credits, posts, and saved card from untrusted text the agent reads.

## Disconnect or uninstall

Manage spending limits or revoke access anytime on [your connected apps](https://longstories.ai/oauth/longstories-agent/connections) page.

To remove the plugin from Hermes:

```bash
hermes mcp remove longstories
hermes plugins remove longstories
```

## Links

- [LongStories for agents guide](https://longstories.ai/resources/guides/longstories-for-agents)
- Support: support@longstories.ai
- [Privacy policy](https://longstories.ai/legal/privacy.html) · [Terms of service](https://longstories.ai/legal/terms)
