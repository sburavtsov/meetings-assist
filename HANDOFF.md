# Meetings Assist service handoff

## Current deployment

On November 27, 2026, the macOS `com.meetings-assist` launch agent was restarted with YouGile transcript attachments enabled. The live check attached the transcript to the November 26 16:53 recap and downloaded it again. The UTF-8 file matched the generated transcript byte for byte. A second attachment attempt left one file in the card chat. All 49 offline tests passed.

Use these commands to inspect the running service and its log. Restart the launch agent after changing Python code, once the current recording has finished processing.

```sh
launchctl print "gui/$(id -u)/com.meetings-assist"
tail -n 100 ~/Library/Logs/meetings-assist.log
launchctl kickstart -k "gui/$(id -u)/com.meetings-assist"
```

After a restart, check for a fresh `watching` line in the log. The watched folder comes from `watch.dir` in `~/.meetings-assist/config.json`. Credentials and the agenda database live under `~/.meetings-assist`. Keep those files and meeting artifacts out of Git.

## Recap cards and agenda

- `report.render_transcript()` builds the `.txt` from the saved analysis, using the same utterances and gaps as the local Markdown report.
- `YougileAdapter.push()` creates the recap first and keeps it at `created[0]` in `.tasks.json`. It uploads the transcript and attaches it in that card's chat. Retries reuse task creation keys and look up **Full transcript (.txt)** in the chat before uploading. [YouGile adapter](adapters/tasks_yougile.py)
- Existing `.tasks.json` markers keep completed recordings out of the watcher queue. To attach a transcript to a specific historical recap, use `YougileAdapter.attach_transcript()` with the verified recap ID and its saved `.analysis.json`. Preserve the marker to retain the existing card IDs.
- `/agenda` assembles the list in the bot. The latest eligible assembled agenda is reserved for one recording. The card description shows the topics left open or undiscussed. Telegram approval applies carry-over to the bot's list. [Agenda workflow](README.md#optional-meeting-agenda-from-the-bot)

## Troubleshooting

- If a recording reached `[2/3]` and has no `.tasks.json` marker, check the log for a card creation or attachment error. The next retry reuses the saved analysis.
- If macOS logs `Operation not permitted` reading a prompt on an external drive, check **System Settings → Privacy & Security → Files & Folders → uv → Removable Volumes**. Enabling this and restarting the watcher restored access on this Mac.
- To check YouGile connectivity, make a credential-free request to `https://ru.yougile.com/api-v2/projects?limit=1`. An HTTP `401` confirms the HTTPS endpoint responded. Use `uv run meetings.py check --online` to verify the configured credentials and destination. On November 25, the tunnel connection stalled before TLS completed. After connectivity recovered, the watcher created the queued cards from the existing transcripts.

Run the offline suite before changing the pipeline or adapter.

```sh
uv run --python 3.12 --with pytest --with 'google-genai>=3.0,<4' pytest -q -p no:cacheprovider tests
```
