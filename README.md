# Git Fireplace README

A 16-bit winter fireplace for your GitHub profile. One animated SVG, no external assets.

<!-- fireplace:start -->
![21 commits and 0 PRs in 7 days](./fireplace.svg)

[**LinkedIn**](https://www.linkedin.com/) · [**Instagram**](https://www.instagram.com/) · [**GitHub**](https://github.com/ndthai0703)
<!-- fireplace:end -->

## Quick start

1. Fork this project into your personal GitHub account. Enable Actions and select **Git Fireplace → Run workflow**. Allow Actions to write repository contents and ensure branch rules permit bot pushes. The daily schedule runs at 02:17 UTC.
2. Embed the image in your profile README. Replace YOUR_USERNAME, repository name and branch as needed. Use a public repository.

```md
![My weekly fireplace](https://raw.githubusercontent.com/YOUR_USERNAME/git-fireplace-readme/main/fireplace.svg)
```

For clickable links below the image on your profile, copy both generate_fireplace.py and .github/workflows/fireplace.yml to the same paths in your USERNAME/USERNAME repository. Copy the two fireplace comment lines surrounding this preview into your README and run the workflow there. GitHub treats embedded SVG as an image, so the plates themselves are not clickable; the Markdown links written between those markers are.

## Configuration

Use Settings → Secrets and variables → Actions → Variables.

| Variable | Meaning |
| --- | --- |
| `GITHUB_USERNAME` | Defaults to the repository owner. Set a personal login for organization forks. |
| `SOCIAL_LINKS` | Up to three `Label=URL` items separated by `;` or new lines. Labels are 1–16 characters. |

```text
LinkedIn=https://www.linkedin.com/in/YOUR_ID; Instagram=https://www.instagram.com/YOUR_ID; GitHub
```

`GitHub` alone links to your profile. LinkedIn, Instagram and YouTube without a URL link to the site homepage until you set one. Icons are generic symbols for LinkedIn, Instagram, GitHub, YouTube, Portfolio and Email; other labels get a chain icon.

The flame grows up to 60 commits. Each opened PR adds a log to the rack, up to 12 visible logs. Counts show the GitHub contributions available to the token over the past 168 hours.

## Local use

Python 3.10+ standard library. CLI flags override environment variables. Actions supplies its token automatically. For live local runs set GH_TOKEN or GITHUB_TOKEN securely. Never commit tokens.

```sh
python generate_fireplace.py --demo
python -m unittest
python generate_fireplace.py --username YOUR_USERNAME
python generate_fireplace.py --username YOUR_USERNAME --links "Portfolio=https://example.com; YouTube=https://youtube.com/@YOUR_ID; GitHub"
```

![Git Fireplace](https://raw.githubusercontent.com/ndthai0703/git-fireplace/main/fireplace.svg)

Demo mode replaces generated content with sample data. MIT licensed.
