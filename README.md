# Opus Plays Ultra Sun

Claude Opus 5.6 plays Pokémon Ultra Sun from a new game under Nuzlocke rules, live on YouTube and Twitch.

This repository is the software behind the stream. It is updated while the run is going on: every time a tool is changed in the running game, the change is committed here, with the reason. If a tool was fixed because the player got stuck, you can see what was wrong and what changed.

- YouTube: https://www.youtube.com/watch?v=a6eXbxBWZn8
- Twitch: https://www.twitch.tv/ksia2003

## Rules of the run

- A Pokémon that faints is gone for good. It may not battle again.
- Only the first Pokémon met in each place may be caught.
- Every catch gets a nickname.
- No loading a save to undo a loss or a mistake. Saves are used only when the emulator crashes; the run then goes on from a backup that is a few minutes old at most.
- No walkthroughs and no searching. Opus has only what it already knows.
- No human plays. Opus decides every turn of a trainer battle itself.

The Nuzlocke rules are enforced by the software ([nuzlocke.py](nuzlocke.py)), not left to the player's honesty.

## What Opus sees and does

Opus does not play from the picture alone.

- It gets the picture of the game, and also text read from the game's memory: dialogue, its team, HP, the bag, where people stand, and the shape of the ground.
- It answers with one or two sentences of thought and a short piece of Python. The code runs beside the emulator and calls commands such as `go(x, z)`, `move("Water Gun")` or `use_item("Potion", 2)`.
- When someone joins the team or is lost, "strategy time" opens: the game waits, and Opus rethinks the whole team at full depth.
- It can put a question to the viewers. They vote, and Opus sees only the counts, never the chat.

Everything Opus is told is in [manual.md](manual.md) and [nuzlocke.md](nuzlocke.md).

## What is changed in the game

- It runs at three times normal speed. The music is played separately at its true speed.
- Catch rates are raised to the maximum for everything except legendary Pokémon and Ultra Beasts, so that one unlucky ball does not end a catch.

## What people do

People and an AI assistant write and repair the tools while Opus plays. They do not tell Opus what to do in the game. What they changed, and when, is the commit history of this repository.

## Files

- `player.py`: the conversation with Opus
- `host.py`: runs beside the emulator and carries out Opus's code
- `game.py`, `menu.py`, `fight.py`, `town.py`, `pcbox.py`: walking, menus, battles, Pokémon Centers and shops, boxes
- `guard.py`: what Opus's code is allowed to do
- `strategy.py`, `nuzlocke.py`: the strategy sheet and the rules
- `addr.py`: where this game keeps things in memory
- `overlay/`, `scene.py`, `say.py`: the stream's screen
- `music/`: the true-speed music player
- `live.py`, `roll.sh`, `recover.sh`: keep the stream up, swap tools during the run, bring the game back after a crash

Paths and account names have been replaced. The game itself, its music and pictures, and all keys are not here.
