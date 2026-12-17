import sys

from shared import process_repos

if __name__ == "__main__":
	sys.exit(process_repos(["git", "push"], "Git Push All"))