import os
import subprocess
import sys


def run_cmd(cmd, cwd=None, allow_fail=False):
	"""
	Executes system commands reliably across platforms (Windows/Linux/Mac).
	Uses array arguments to bypass shell-parsing issues on different terminals.
	"""
	print(f"Running: {' '.join(cmd)}")
	result = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)

	if result.returncode != 0 and not allow_fail:
		print(f"Error: {result.stderr.strip()}")
		raise subprocess.CalledProcessError(result.returncode, cmd, output=result.stdout, stderr=result.stderr)
	return result.stdout.strip()


def find_git_repos(root):
	"""Collect every git repository (working tree) under root, nested ones excluded."""
	repos = []
	for current, dirs, files in os.walk(root):
		if ".git" in dirs or ".git" in files:
			repos.append(current)
			# Do not descend into the repo: submodules/nested repos are pulled from the top level.
			dirs[:] = []
	return sorted(repos)


if __name__ == "__main__":
	if len(sys.argv) < 2:
		print("Usage: python git-pull-all.py <root_folder>")
		sys.exit(1)

	root = sys.argv[1]
	if not os.path.isdir(root):
		print(f"Error: '{root}' is not a directory.")
		sys.exit(1)

	repos = find_git_repos(root)
	if not repos:
		print(f"No git repositories found under '{root}'.")
		sys.exit(0)

	failed = 0
	for repo in repos:
		print(f"\n[Git Pull All] Pulling {repo}")
		try:
			output = run_cmd(["git", "pull"], cwd=repo)
			if output:
				print(output)
			print("[Git Pull All] ✨ Success!")
		except subprocess.CalledProcessError:
			failed += 1
			print(f"[Git Pull All] ❌ Pull failed in {repo}.")

	print(f"\n[Git Pull All] Done. {len(repos)} repository checked, {failed} failed.")