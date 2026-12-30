# Codespace Django starter

A minimal, runnable Django project for local development and GitHub
Codespaces. The starter exposes a single JSON health endpoint at `/`.

## Run locally

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

Open <http://localhost:8000/>. The response should be:

```json
{"service":"codespace-django","status":"ok"}
```

## Update Python dependencies

Edit direct pins in `requirements.in`. Regenerate `requirements.txt` using
the command in its header (tested with uv 0.13.9). To refresh a transitive
dependency, add `--upgrade-package NAME`. Review the versions and hashes,
then install into a fresh virtual environment and run the validation steps
below. Commit both files together. CI checks that the locked versions
satisfy the direct pins. Builds accept only wheels with listed hashes.

## Run in a Codespace

Rebuild the dev container to install dependencies. Its post-start hook runs
`bash scripts/start-local.sh` and forwards port 3000. On a managed Cloud
computer, put that command in the Cloud **Start skill** after the virtual
environment has been installed. The script also resumes an existing local
OpenShell Docker gateway when its binaries and TLS state are available.
Check it with `openshell status`. Service logs are under `~/.local/state`.

## Use a 1Password Environment (optional)

The starter runs without a mount. The loader accepts only a private, user-owned FIFO. For local development, create a dedicated
1Password Environment using the names in `.env.example`. Generate a unique
`DJANGO_SECRET_KEY` in 1Password. Keep production credentials separate.

1. Install [1Password desktop](https://support.1password.com/install-linux/)
   on the machine running Django. On Linux use the system package so the
   installer can configure MCP permissions.
2. Sign in, open Settings → Developer, and enable **Integrate with MCP clients**
   if using Codex. Configure the [local MCP server](https://www.1password.dev/environments/mcp-codex-server)
   with the command `1password-mcp` and approve the connection.
3. Ask Codex to mount the named Environment at `/workspace/.env`, or use
   [1Password local .env files](https://www.1password.dev/environments/local-env-file/).
   Choose a writable path visible to both applications. Use the Codespace-Django environment for this workspace. Leave the path unused
   until 1Password creates the mount.
4. From the project directory, activate the virtual environment and run

   ```bash
   export DJANGO_ENV_FILE=/workspace/.env
   python manage.py check
   python manage.py runserver --noreload
   ```

The loader allows 25 seconds for approval and delivery, with a 1 MiB limit.
If approval times out, unlock 1Password and retry. A configured mount requires
a nonempty `DJANGO_SECRET_KEY` from the mount or the process environment.
The startup script respects `DJANGO_ENV_FILE` first, then checks `/workspace/.env`.

Use the actual absolute mount path if different. Existing process variables
take precedence. Restart Django after changes. Run `unset DJANGO_ENV_FILE`
to return to the defaults. Never copy secret values into the example file.
Git ignores local `.env` files inside this repository.

### Optional desktop installation in a dev container

For an amd64 Linux container with a graphical session, change
`INSTALL_1PASSWORD` to `"true"` in `.devcontainer/devcontainer.json` and
rebuild. The build installs the desktop package and checks for the MCP
command and group. Sign in after building. This does not configure a display
or share the host's 1Password session. Leave the flag off for headless
Codespaces and use Codespaces secrets for the same Django variables.

## Validate

```bash
python manage.py check
python manage.py test
```

## Render production

The Blueprint runs the stateless health endpoint under Gunicorn on the
free plan. Render generates the production key and supplies the public
hostname. Production rejects a local mount. HTTPS is enforced behind
Render's proxy. HSTS is limited to this host without preload. No data
is persisted on the ephemeral filesystem. Provision durable storage
before adding stateful features. Deploy subsequent releases manually.

## Dependency security checks

CI and the weekly audit call the same read-only Python audit workflow.
It checks the Linux application and scanner locks against PyPI advisories.
A failed lookup or a known vulnerability fails the scan. Check the job log
to distinguish these cases. The weekly report links to the run even when
the scan fails. Scheduled runs use the default branch.

To reproduce with Python 3.12 on Linux, use a separate virtual environment
outside the project and run the following commands from the repository root.

```bash
python -m pip install --require-hashes --only-binary=:all: -r .github/audit/requirements.txt
python -m pip_audit --strict --disable-pip --require-hashes -r requirements.txt -r .github/audit/requirements.txt
```

Update the scanner separately in `.github/audit/requirements.in` and regenerate
its lock with the command in the lockfile header.
