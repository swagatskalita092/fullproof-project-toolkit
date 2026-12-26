# Fullproof Project Toolkit

Finds the bugs your passing tests miss. The audit starts your project, attacks it the way a stranger would, and shows every hole with the request that proves it.

## Install

```
/plugin install fullproof --marketplace swagatskalita092/fullproof-project-toolkit
```

## Start

| Command | What it does |
|---|---|
| `/fullproof:project-self-audit` | Attacks the project that is open and reports what it could break |
| `/fullproof:fullproof-autopilot` | Builds a new project from an idea, attacks it and documents it. Stops three times for your approval |
| `/fullproof:defend-your-project` | Rehearses the interview questions about a finished project |
| `/fullproof:start-here` | Asks where you are stuck and points to one of the 15 skills |

## What it does on your computer

The plugin is text only: 15 skills and one subagent. It has no program of its own, no hooks, no server and no tracking, and it sends nothing anywhere by itself.

Its instructions ask Claude to use the tools you allow:

- **The audit** starts your project on your computer, sends requests to that local copy and runs its tests. It uses a copy with test data and an empty database, and asks before it changes your files.
- **The autopilot** searches the web for ideas, writes a new project, installs what that project needs, runs its tests and commits locally. It never pushes. It keeps short notes about earlier runs in your project's memory, if you have one.

Only audit projects you own or are allowed to test, never a live service.

## Limits

In a blind test on three small apps with 15 hidden bugs, the audit and the plain sentence "Find the bugs in this project." found the same: all of them. Larger projects are not tested yet. What the audit adds is a fixed routine: safety rules, a real request behind every finding, and a check of your docs and claims. Check every finding yourself.

## More

The method, examples, the test data and two finished projects are in the [repository](https://github.com/swagatskalita092/fullproof-project-toolkit). MIT licence. By Swagat Subhash Kalita.
