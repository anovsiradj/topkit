import os
import subprocess
import sys

sys.stdout.reconfigure(line_buffering=True)


def run_cmd(cmd, cwd=None, allow_fail=False):
	"""
	Executes system commands reliably across platforms (Windows/Linux/Mac).
	Uses array arguments to bypass shell-parsing issues on different terminals.
	Both stdout and stderr are streamed live to the terminal (no capture).
	"""
	print(f"Running: {' '.join(cmd)}")
	result = subprocess.run(cmd, cwd=cwd, text=True)

	if result.returncode != 0 and not allow_fail:
		raise subprocess.CalledProcessError(result.returncode, cmd)


def is_git_repo_root(directory):
	"""True only if directory is the top level of a real working tree.
	Without this, a stray .git entry makes git commands walk up to an enclosing
	repo, operating on the wrong repository."""
	try:
		result = subprocess.run(
			["git", "rev-parse", "--show-toplevel"],
			cwd=directory, text=True, capture_output=True,
		)
	except OSError:
		return False
	if result.returncode != 0:
		return False
	return result.stdout.strip() == os.path.realpath(directory)


def find_git_repos(root):
	"""Collect every git repository (working tree) under root, nested ones excluded."""
	repos = []
	for current, dirs, files in os.walk(root):
		if ".git" in dirs or ".git" in files:
			if not is_git_repo_root(current):
				continue
			repos.append(current)
			# Do not descend into the repo: submodules/nested repos are handled from the top level.
			dirs[:] = []
	return sorted(repos)


def process_repos(git_cmd, label):
	"""
	Shared entry point: validate args, find git repositories under <root_folder>,
	then run git_cmd in each repository. Failures are counted, never abort the run.
	"""
	action = git_cmd[-1].capitalize()  # "Pull" / "Push" (also used for "Pulling"/"Pushing")

	if len(sys.argv) < 2:
		print(f"Usage: python {os.path.basename(sys.argv[0])} <root_folder>")
		return 1

	root = sys.argv[1]
	if not os.path.isdir(root):
		print(f"Error: '{root}' is not a directory.")
		return 1

	repos = find_git_repos(root)
	if not repos:
		print(f"No git repositories found under '{root}'.")
		return 0

	failed = 0
	for repo in repos:
		print(f"\n[{label}] {action}ing {repo}")
		try:
			run_cmd(git_cmd, cwd=repo)
			print(f"[{label}] ✨ Success!")
		except subprocess.CalledProcessError:
			failed += 1
			print(f"[{label}] ❌ {action} failed in {repo}.")

	print(f"\n[{label}] Done. {len(repos)} repository checked, {failed} failed.")
	return 0