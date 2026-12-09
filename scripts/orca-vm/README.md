# instabox per-workspace environment

`orca.yaml` defines the `instabox` recipe: each Orca workspace gets its own instabox
sandbox, reached over SSH (Orca's SSH mode; nothing runs `orca serve`). The scripts
here create, suspend, resume and destroy that sandbox. `scripts/setup.sh` is the
`scripts.setup` hook for every workspace, local or remote.

## How it fits together

- **Image.** `instabox-base-snapshot.sh` builds `orca-cm-base` from the `agent-browser`
  template, which already has git, gh, Python 3.13 and Node. It adds OpenCode 2 (`opencode`
  and `opencode2`), plus a git credential helper for github.com. `instabox-base-auth.sh`
  boots that image, waits for the OpenCode sign-in and saves `orca-cm-base-authed`.
  `create` boots from the signed-in snapshot (`snapshotId` in `instabox-state.json`).
- **Git.** The repository is public, so cloning needs no token. Pushes use the instabox
  org Secret `GH_TOKEN` (hosts `github.com` and `api.github.com`), selected on each box.
  The box sees only a placeholder, which the instabox proxy swaps for the token. The
  credential helper loads that placeholder from `/run/instabox/secrets/env`, because
  Orca's relay runs git in non-login shells that skip `/etc/profile.d`.
- **SSH.** Orca dials `ssh.instabox.sh:2222` as the box id with the system `ssh`. The
  identity file is a link in `~/.config/instabox/ssh/orca/<box-id>` next to a
  `<box-id>-cert.pub` link, so OpenSSH presents the box's certificate without
  extra options. No credential is written into Orca's state. `~/.ssh/known_hosts` must
  trust the instabox CA once; `create` explains how when it does not.
- **State.** `instabox-state.json` holds only non-secret wiring: snapshot ids, repo
  URL, ref and project root. Any key can be overridden with an `INSTABOX_<KEY>`
  environment variable (for example `INSTABOX_SNAPSHOT_ID`).

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:d659cc3c1b83495d59cb8de178acd1f97057c5f6b61921373e51c7b8d6d15d7d -->

## First-time setup (on the desktop that runs Orca)

1. `instabox login`, then save the token once:
   `gh auth token | instabox secrets set GH_TOKEN --host github.com --host api.github.com`.
2. Trust the instabox SSH CA. instabox writes its CA file the first time it issues a
   box certificate, so on a new desktop the file is missing until a box exists. Then the
   first `create` (or step 6) creates the box, stops with this command and removes the
   box again; run the command and retry.
   ```sh
   mkdir -p ~/.ssh &&
     grep '^@cert-authority \[ssh.instabox.sh\]:2222 ' \
       "${INSTABOX_SSH_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/instabox/ssh}/known_hosts" \
       >> ~/.ssh/known_hosts
   ```
3. `scripts/orca-vm/instabox-base-snapshot.sh`
4. `scripts/orca-vm/instabox-base-auth.sh start`, then sign in. Without a terminal, run
   `instabox exec --background orca-cm-base-auth -- 'opencode2 auth login opencode --method device </dev/null'`
   and open the URL and code from `instabox jobs logs orca-cm-base-auth <job>`.
5. `scripts/orca-vm/instabox-base-auth.sh finish`
6. Check: `orca vm recipe doctor instabox --repo-path . --provision --json`.

## Renewal

If the OpenCode sign-in in the snapshot has expired, re-run steps 4 and 5 to
create a fresh signed-in snapshot for new workspace boxes. To refresh sign-in
on an existing box, run `opencode2 auth login` in its Orca workspace terminal,
select OpenCode, and complete sign-in.

To rebuild with a newer template or OpenCode, re-run steps 3 to 5. Step 3
creates a temporary build box, and step 4 creates a separate sign-in box.
The free plan allows only one sandbox at a time. Before re-running steps 3 to 5
(or just steps 4 and 5), save your work outside the workspace box (for example,
commit and push it), then remove the box with `instabox rm --yes <workspace-box>`.

<!-- /coderabbit-ai-generated:v1 -->

## Limits

- On the free instabox plan, only one sandbox exists at a time, so only one workspace
  can use this recipe at once. A run lasts 120 to 480 minutes before the box pauses;
  the next SSH connection wakes it.
- instabox SSH certificates last at most 24 hours. `create` and `resume` issue a fresh
  one. A workspace connected for longer than that without an Orca sleep and wake
  needs `instabox ssh-cert <box> --ttl 86400`.
- A bare box has no `orca` CLI; Orca brings its relay only when a workspace connects.
  Run `orca vm env doctor --run-setup --json` from a terminal in a connected workspace.
- The template also ships Claude Code and Codex, signed out. `orca vm env doctor`
  warns about them. That is expected: OpenCode is this environment's agent.
