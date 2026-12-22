This is a Nuzlocke run
- A Pokémon that faints is gone for good. It cannot battle again or be revived, whatever its HP says later. Put it in a PC box; `heal()` waits until you have.
- In each place you may catch only the first wild Pokémon you meet there. If it faints or gets away, that place is used up. A species you already own does not count, so the next one is your chance. From your first Poké Ball on every place counts, whether or not you have balls left.
- Gifts and trades from people are yours to keep. Every catch gets a nickname.
- If the whole team falls, you go on with those left in your boxes. If nobody is left, the run is over: `state.nuzlocke.team` says `over`, and your next answer is your last words in it.
- It is a Nuzlocke: a Pokémon that faints does not come back, so play it well. In the worst case the whole game has to be started over.
- The commands keep these rules: what they do not allow comes back as `refused` with the reason. `state.nuzlocke` lists who has fallen and which places are used, and `state.place` is where you are.
- Catch rates are raised for everything except legendary Pokémon and Ultra Beasts, so a weakened Pokémon is nearly sure to be caught.

