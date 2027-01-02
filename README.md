# repo-to-game

[![test](https://github.com/nabilaraf41/repo-to-game/actions/workflows/test.yml/badge.svg)](https://github.com/nabilaraf41/repo-to-game/actions/workflows/test.yml)

Learn a codebase by playing it. This turns a Python repo into a platform game where **the code is the level**.

**[Play in your browser](https://nabilaraf41.github.io/repo-to-game/)**: my own projects, Flask, Requests, Click, or paste a link to your public Python repo.

![A small robot climbing down lines of Python code](docs/demo.gif)

Every platform is a real line from the repo. Doors block the way after each function, and they only open if you understood what you just climbed past. The longest function in each file is the boss, with up to three questions.

![A boss question](docs/question.png)

## Make a game from your repo

```
pip install git+https://github.com/nabilaraf41/repo-to-game
repo-to-game                                   # this folder
repo-to-game https://github.com/pallets/flask  # or any public repo
repo-to-game --only src/api                    # only the part you care about
```

You get one file, `game.html`. Open it in a browser. It works offline and has no dependencies. Python 3.10+.

### In Claude Code

```
/plugin marketplace add nabilaraf41/repo-to-game
/plugin install repo-to-game@repo-to-game
/repo-to-game
```

## How to play

| Key | |
|---|---|
| ← → | run |
| space | jump (a short press is a short hop) |
| ↓ | drop through a line |
| 1 to 4 | answer |

- Land on bugs to squash them. Touch them from the side and you lose a heart.
- A fall of more than 6 lines hurts too.
- Stuck at a door? Pay one star to look at the code again.
- Rank A needs all your hearts and 6 of every 10 stars.
- Lost 5 times on the same level? You can continue from where you are with full hearts. The best rank is then C.

On a phone, use the buttons on the screen.

## Where the questions come from

It reads the code with Python's own parser (`ast`). It never runs it, and there is no AI involved, so an answer can't be made up. There are five kinds of questions: the missing line, what a function calls, what it takes in, what it returns, and which function a docstring belongs to.

## Limits

- Python only for now. [JavaScript is next](https://github.com/nabilaraf41/repo-to-game/issues), help is welcome.
- It uses functions of 5 to 32 lines. A very small repo may give one level, or none.
- On the website, a repo link works for public GitHub repos and reads up to 150 Python files. The game is made in your browser.
- `game.html` contains parts of your code. Don't put it online if the repo is private.
- The questions check that you read the code. They can't tell if you understood why it was written.

## Licence

MIT. The demo games contain code from Flask, Click and Requests, under [their own licences](docs/licences).
