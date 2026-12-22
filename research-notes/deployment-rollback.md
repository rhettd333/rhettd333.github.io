# Deployment rollback note

Purpose: Restore the last known good version if a push to main deploys incorrect information or breaks the page on GitHub Pages.

Repo only. Never publish this file. Keep it outside the deploy workflow allowlist.

1. Identify the bad commit and the last known good commit. Review recent commits and the GitHub Actions deploy run history. Use the commit from the last successful deploy that served the correct page as the reference.

   ```bash
   git log --oneline -10
   ```

2. Revert the bad commit to preserve history. For a range, use `git revert <oldest-bad-commit>^..<newest-bad-commit>`. If a revert conflicts, resolve the conflicts by restoring the last known good file contents, then stage the resolution and run `git revert --continue`. Push the completed revert to main. Do not rewrite history or force push.

   ```bash
   git revert <bad-commit-hash>
   git push origin main
   ```

3. If revert is not workable, restore the affected published files from the last known good commit and commit the restoration as a new commit. Replace the paths below with the affected published file paths. Include any affected files in `assets` when needed. Then push without force.

   ```bash
   git restore --source <last-known-good-commit> -- index.html styles.css
   git add index.html styles.css
   git commit -m "Restore last known good published files"
   git push origin main
   ```

4. Wait for the GitHub Actions deploy run for the rollback commit to finish successfully. Run the repository checks.

   ```bash
   python3 scripts/verify-all.py
   python3 scripts/check-deployment-content.py
   ```

5. Check the live response codes. The home page must return 200 and BRIEF.md must return 404.

   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' https://rhettd333.github.io/
   curl -s -o /dev/null -w '%{http_code}\n' https://rhettd333.github.io/BRIEF.md
   ```

6. Capture the visual check and read both screenshots.

   ```bash
   bash ~/workspace/tools/chrome/shot.sh https://rhettd333.github.io/ /tmp/personal-devcycle-visual
   ```

7. Record the incident and rollback commit in the run log. Update BACKLOG.md if the rolled back item needs to be reopened or marked Blocked.
