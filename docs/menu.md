# Menus, shops, saves and the title

What each page does and by which rules. The code is in the modules `menu` (`C2:15E8-F2A8`, `C6:E91B-FCD7`, the inns `C4:5393-5453`), `save` (`C0:E28C-F01A`) and `title` (`C0:7915-A309`,
`C0:BF72-E28C`). The files with words, windows and places: [formats/menu.md](formats/menu.md). What a blow or a value of a member does in a fight is in the page of the battles, not here.

```
python tools/show.py Menu_ItemsConfirm             a routine with its header
python tools/game/menuplay.py                      plays all of this in the emulator and holds it against the rules below
python tools/game/menuplay.py mod                  the same with changed files
python tools/game/menupage.py check                the tables of this page against the ROM
```

## How a page runs

The menu is one object, `menuObject` (`7E:2000`, struct `MenuObject`), in the place of the player on the map. `Menu_Open` (`C2:6FA0`) puts the upper part of the video memory aside, `Menu_Close` (`C2:727C`) puts it
back and draws the map anew. In between `Menu_Run` (`C2:BA8D`) runs once in each frame:

1. The cursor goes a quarter of its way to `goalX`, `goalY`, at least one pixel (`Menu_StartCursor`). While it goes, while the light fades (`fadeCount`) and while something waits for its copy to the
   video memory (`vramCopies`), no button counts.
2. The first pressed button of the order confirm, cancel, menu, target, L, R, up, down, left, right runs its routine. Which one depends on `state`, a row of ten addresses in `Menu_ConfirmRoutines` (`C2:15E8`), 20 bytes each.
   In state `$20` a held button counts, in all others a new press or the repetition of a held one.
3. The step of the page (`Menu_PageSteps`, `C2:BC36`) moves lists and figures.

| `page` | | Opens | Step | State at first |
|---|---|---|---|---|
| 0 | main page | `Menu_OpenMain` | `Menu_StepMain` | 0 to 7, as it was left (`mainChoice`) |
| 1 | things | `Menu_OpenItems` | `Menu_StepItems` | `$1E` |
| 2 | equipment | `Menu_OpenEquipment` | `Menu_StepEquipment` | `$37` |
| 3 | status | `Menu_OpenStatus` | `Menu_StepStatus` | `$19` |
| 4 | order of the party | `Menu_OpenOrder` | `Menu_StepOrder` | `$36` |
| 5 | settings | `Menu_OpenSettings` | `Menu_StepSettings` | `$34` |
| 6 | strategy | `Menu_OpenStrategy` | `Menu_StepStrategy` | `$2C` |
| 7 | save | `Menu_OpenSave` | `Menu_StepSave` | `$30` |
| 8 | name entry | `Menu_OpenName` | `Menu_StepName` | `$38` |
| 9 | load | `Menu_OpenLoad` | `Menu_StepSave` | `$31` |
| 10 | arts and spells | `Menu_OpenSkills` | `Menu_StepSkills` | `$40` |
| 11 | shop | `Shop_Open` | `Shop_Step` | `$4B` |

What each button does in each of the 86 states. A name without a module begins with `Menu_`; a button that is not in the row does nothing.

<!-- buttons: written by tools/game/menupage.py -->

| State | | Buttons |
|---|---|---|
| `$00` | `AT_MAIN_SKILLS` | confirm `AskMember`; cancel `Leave`; up, down `ToEquipment`; left `ToSave`; right `ToItems` |
| `$01` | `AT_MAIN_ITEMS` | confirm `GoItems`; cancel `Leave`; up, down `ToStrategy`; left `ToSkills`; right `ToOrder` |
| `$02` | `AT_MAIN_ORDER` | confirm `GoOrder`; cancel `Leave`; up, down `ToStatus`; left `ToItems`; right `ToSettings` |
| `$03` | `AT_MAIN_SETTINGS` | confirm `GoSettings`; cancel `Leave`; up, down `ToSave`; left `ToOrder`; right `ToEquipment` |
| `$04` | `AT_MAIN_EQUIPMENT` | confirm `AskMember`; cancel `Leave`; up, down `ToSkills`; left `ToSettings`; right `ToStrategy` |
| `$05` | `AT_MAIN_STRATEGY` | confirm `GoStrategy`; cancel `Leave`; up, down `ToItems`; left `ToEquipment`; right `ToStatus` |
| `$06` | `AT_MAIN_STATUS` | confirm `AskMember`; cancel `Leave`; up, down `ToOrder`; left `ToStrategy`; right `ToSave` |
| `$07` | `AT_MAIN_SAVE` | confirm `GoSave`; cancel `Leave`; up, down `ToSettings`; left `ToStatus`; right `ToSkills` |
| `$08` | `AT_BATTLE_RATE` | confirm `BattlesConfirm`; cancel `BattlesCancel`; left `BattlesLeft`; right `BattlesRight` |
| `$09` | `AT_ITEMS_HEAD` | confirm `SortConfirm`; cancel `SortCancel`; up `SortToStoryThings`; down `SortToList`; left `SortLeft`; right `SortRight` |
| `$0A` | `AT_TARGET_FIRST` | confirm `TargetConfirm`; cancel `TargetCancel`; up, down `TargetToThird`; left, right `TargetToSecond` |
| `$0B` | `AT_TARGET_SECOND` | confirm `TargetConfirm`; cancel `TargetCancel`; up, down `TargetToFourth`; left, right `TargetToFirst` |
| `$0C` | `AT_TARGET_THIRD` | confirm `TargetConfirm`; cancel `TargetCancel`; up, down `TargetToFirst`; left, right `TargetToFourth` |
| `$0D` | `AT_TARGET_FOURTH` | confirm `TargetConfirm`; cancel `TargetCancel`; up, down `TargetToSecond`; left, right `TargetToThird` |
| `$0E` | `AT_MUSIC` | confirm, cancel, menu, target, L, R, up, down, left, right `PlayNotes` |
| `$0F` | `AT_GIVE` | confirm `GiveConfirm`; cancel `GiveCancel`; target `ItemsChangeView`; left `GiveLeft`; right `GiveRight` |
| `$10` | `AT_FOOD` | confirm `FoodConfirm`; cancel `FoodCancel`; up `FoodLeft`; down `FoodRight` |
| `$11` | `AT_ORDER_SWAP` | confirm `SwapBegin`; cancel `BackToMain`; down `OrderToParty`; left `OrderToRestore`; right `OrderToOk` |
| `$12` | `AT_FITTING` | confirm `FittingChoose`; cancel `EquipListCancel`; target `FittingChangeView`; L `FittingPageUp`; R `FittingPageDown`; up `FittingUp`; down `FittingDown` |
| `$13` | `AT_ASK_FIRST` | confirm `AskMemberConfirm`; cancel `AskMemberCancel`; up, down `AskToThird`; left, right `AskToSecond` |
| `$14` | `AT_ASK_SECOND` | confirm `AskMemberConfirm`; cancel `AskMemberCancel`; up, down `AskToFourth`; left, right `AskToFirst` |
| `$15` | `AT_ASK_THIRD` | confirm `AskMemberConfirm`; cancel `AskMemberCancel`; up, down `AskToFirst`; left, right `AskToFourth` |
| `$16` | `AT_ASK_FOURTH` | confirm `AskMemberConfirm`; cancel `AskMemberCancel`; up, down `AskToSecond`; left, right `AskToThird` |
| `$17` | `AT_EQUIP_TAKE_OFF` | confirm, down `EquipChoose`; cancel `BackToMain`; left `EquipToPutOn`; right `EquipToBest` |
| `$18` | `AT_EQUIP_BEST` | confirm, down `EquipChoose`; cancel `BackToMain`; left `EquipToTakeOff`; right `EquipToPutOn` |
| `$19` | `AT_STATUS` | confirm `StatusConfirm`; cancel `BackToMain`; up `StatusUp`; down `StatusDown`; left `StatusPrevious`; right `StatusNext` |
| `$1A` | `AT_EQUIP_MEMBER` | confirm `BestEquipment`; cancel `EquipCancel`; up `EquipToLastPlace`; down `EquipToFirstPlace`; left `EquipLeft`; right `EquipRight` |
| `$1B` | `AT_EQUIP_PLACES` | confirm `OpenFitting`; cancel `EquipCancel`; target `FittingChangeView`; up `EquipPlaceUp`; down `EquipPlaceDown` |
| `$1C` | `AT_ORDER_RESTORE` | confirm `OrderRestore`; cancel `BackToMain`; down `OrderToParty`; left `OrderToOk`; right `OrderRightOfRestore` |
| `$1D` | `AT_ORDER_PARTY` | confirm `OrderPickUp`; cancel `OrderPutBack`; up `OrderToOk`; left `OrderLeft`; right `OrderRight` |
| `$1E` | `AT_ITEMS_LIST` | confirm `ItemsConfirm`; cancel `ItemsCancel`; target `ItemsChangeView`; L `ItemsPageUp`; R `ItemsPageDown`; up `ItemsUp`; down `ItemsDown`; left `ItemsLeft`; right `ItemsRight` |
| `$1F` | `AT_TAKE_OFF_PLACES` | confirm `TakeOff`; cancel `EquipCancel`; target `FittingChangeView`; up `TakeOffUp`; down `TakeOffDown` |
| `$20` | `AT_ORDER_CARRY` | confirm `OrderPutDown`; cancel `OrderWalkBack`; left `OrderWalkLeft`; right `OrderWalkRight` |
| `$21` | `AT_TEXT_SPEED` | cancel `BackToMain`; up `SettingToOk`; down `SettingToConfirm`; left `TextSpeedDown`; right `TextSpeedUp` |
| `$22` | `AT_TOP_RED` | cancel `BackToMain`; up `SettingFromBelow`; down `SettingToTopGreen`; left `ColourLess`; right `ColourMore` |
| `$23` | `AT_TOP_GREEN` | cancel `BackToMain`; up `SettingToTopRed`; down `SettingToTopBlue`; left `ColourLess`; right `ColourMore` |
| `$24` | `AT_TOP_BLUE` | cancel `BackToMain`; up `SettingToTopGreen`; down `SettingToBottomRed`; left `ColourLess`; right `ColourMore` |
| `$25` | `AT_BUTTON_CONFIRM` | confirm `SetButtonConfirm`; cancel `SetButtonCancel`; menu `SetButtonMenu`; target `SetButtonTarget`; up `SettingToSpeed`; down `SettingToCancel` |
| `$26` | `AT_BUTTON_CANCEL` | confirm `SetButtonConfirm`; cancel `SetButtonCancel`; menu `SetButtonMenu`; target `SetButtonTarget`; up `SettingToConfirm`; down `SettingToMenu` |
| `$27` | `AT_BUTTON_MENU` | confirm `SetButtonConfirm`; cancel `SetButtonCancel`; menu `SetButtonMenu`; target `SetButtonTarget`; up `SettingToCancel`; down `SettingFromBelow` |
| `$28` | `AT_BUTTON_TARGET` | confirm `SetButtonConfirm`; cancel `SetButtonCancel`; menu `SetButtonMenu`; target `SetButtonTarget`; up `SettingToMenu`; down `SettingToSound` |
| `$29` | `AT_BOTTOM_RED` | cancel `BackToMain`; up `SettingToTopBlue`; down `SettingToBottomGreen`; left `ColourLess`; right `ColourMore` |
| `$2A` | `AT_BOTTOM_GREEN` | cancel `BackToMain`; up `SettingToBottomRed`; down `SettingToBottomBlue`; left `ColourLess`; right `ColourMore` |
| `$2B` | `AT_BOTTOM_BLUE` | cancel `BackToMain`; up `SettingToBottomGreen`; left `ColourLess`; right `ColourMore` |
| `$2C` | `AT_STRATEGY_SECOND` | confirm `StrategyConfirm`; cancel `BackToMain`; up `StrategyToFourth`; down `StrategyToThird` |
| `$2D` | `AT_STRATEGY_THIRD` | confirm `StrategyConfirm`; cancel `BackToMain`; up `StrategyToSecond`; down `StrategyToFourth` |
| `$2E` | `AT_STRATEGY_FOURTH` | confirm `StrategyConfirm`; cancel `BackToMain`; up `StrategyToThird`; down `StrategyToSecond` |
| `$2F` | `AT_STRATEGY_CHOICE` | confirm, cancel `StrategyTake`; up `StrategyUp`; down `StrategyDown` |
| `$30` | `AT_SAVE_SLOT` | confirm `SaveConfirm`; cancel `BackToMain`; left `SlotLeft`; right `SlotRight` |
| `$31` | `AT_LOAD_SLOT` | confirm `LoadConfirm`; cancel `LoadCancel`; left `SlotLeft`; right `SlotRight` |
| `$32` | `AT_SAVE_ASK` | confirm `SaveTake`; cancel `SaveAskCancel`; up, down `SaveAskOther` |
| `$33` | `AT_LOAD_ASK` | confirm `LoadTake`; cancel `LoadAskCancel`; up, down `SaveAskOther` |
| `$34` | `AT_SETTINGS_OK` | confirm, cancel `BackToMain`; down `SettingToSpeed`; left, right `SettingToRestore` |
| `$35` | `AT_SETTINGS_RESTORE` | confirm `SettingsRestore`; cancel `BackToMain`; down `SettingToSpeed`; left, right `SettingToOk` |
| `$36` | `AT_ORDER_OK` | confirm, cancel `BackToMain`; down `OrderToParty`; left `OrderLeftOfOk`; right `OrderToRestore` |
| `$37` | `AT_EQUIP_PUT_ON` | confirm, down `EquipChoose`; cancel `BackToMain`; left `EquipToBest`; right `EquipToTakeOff` |
| `$38` | `AT_NAME_LETTERS` | confirm `NameToTable`; cancel `NameDelete`; up, down `NameToDone`; left `NamePlaceLeft`; right `NamePlaceRight` |
| `$39` | `AT_NAME_DONE` | confirm `NameAsk`; cancel `NameCancel`; up, down `NameToLetters`; left, right `NameToRandom` |
| `$3A` | `AT_NAME_RANDOM` | confirm `RandomName`; cancel `NameCancel`; up, down `NameToLetters`; left, right `NameToDone` |
| `$3B` | `AT_NAME_TABLE` | confirm `NameAdd`; cancel `NameTableCancel`; L `NamePageUp`; R `NamePageDown`; up `NameUp`; down `NameDown`; left `NameLeft`; right `NameRight` |
| `$3C` | `AT_NAME_ASK` | confirm `NameTake`; cancel `NameAskCancel`; up `NameAskUp`; down `NameAskDown` |
| `$3D` | `AT_SOUND_MODE` | cancel `BackToMain`; up `SettingFromBelow`; down `SettingToNotice`; left `SettingSoundUp`; right `SettingSoundDown` |
| `$3E` | `AT_BATTLE_NOTICE` | cancel `BackToMain`; up `SettingToSound`; down `SettingToTarget`; left, right `SettingWarning` |
| `$3F` | `AT_TARGET_MODE` | cancel `BackToMain`; up `SettingToNotice`; down `SettingToSkillVoices`; left `SettingTargetUp`; right `SettingTargetDown` |
| `$40` | `AT_SKILLS_HEAD` | cancel `BackToMain`; up `SkillsUp`; down `SkillsDown`; left `SkillsLeft`; right `SkillsRight` |
| `$41` | `AT_SKILLS_OK` | confirm, cancel `BackToMain`; down `SkillsToHead`; left, right `SkillsToRestore` |
| `$42` | `AT_SKILLS_RESTORE` | confirm `SkillsRestore`; cancel `BackToMain`; down `SkillsToHead`; left, right `SkillsUp` |
| `$43` | `AT_ART_BUTTONS` | confirm `ArtButtonConfirm`; cancel `BackToMain`; up `ArtButtonUp`; down `ArtButtonDown` |
| `$44` | `AT_ART_LIST` | confirm `ArtConfirm`; cancel `ArtCancel`; up `ArtUp`; down `ArtDown` |
| `$45` | `AT_SPELL_LIST` | confirm `SpellConfirm`; cancel `BackToMain`; target `SpellSwitch`; up `SpellUp`; down `SpellDown`; left `SpellLeft`; right `SpellRight` |
| `$46` | `AT_SKILL_VOICES` | cancel `BackToMain`; up `SettingToTarget`; down `SettingToVoices`; left, right `SettingSkillVoices` |
| `$47` | `AT_OTHER_VOICES` | cancel `BackToMain`; up `SettingToSkillVoices`; down `SettingFromVoices`; left, right `SettingVoices` |
| `$48` | `AT_LINKED_ARTS` | cancel `BackToMain`; up `SettingToVoices`; down `SettingToColours`; left, right `SettingLinked` |
| `$49` | `AT_STORY_HEAD` | confirm `StoryThingsShow`; cancel `BackToMain`; down `StoryThingsToSort` |
| `$4A` | `AT_STORY_THINGS` | cancel `StoryThingsCancel`; up `StoryThingsUp`; down `StoryThingsDown`; left `StoryThingsLeft`; right `StoryThingsRight` |
| `$4B` | `AT_SHOP_BUY` | confirm `ChooseBuy`; cancel `Leave`; left `ToLeave`; right `ToSell` |
| `$4C` | `AT_SHOP_SELL` | confirm `ChooseSell`; cancel `Leave`; left `ToBuy`; right `ToLeave` |
| `$4D` | `AT_SHOP_LEAVE` | confirm, cancel `Leave`; left `ToSell`; right `ToBuy` |
| `$4E` | `AT_BUY_LIST` | confirm `ListConfirm`; cancel `ListCancel`; target `ChangeView`; up `Up`; down `Down`; left `Less`; right `More` |
| `$4F` | `AT_SELL_LIST` | confirm `ListConfirm`; cancel `ListCancel`; target `ChangeView`; L `PageUp`; R `PageDown`; up `Up`; down `Down`; left `Less`; right `More` |
| `$50` | `AT_SHOP_YES` | confirm `Pay`; cancel `PayCancel`; L `PageUpAsked`; R `PageDownAsked`; up `UpAsked`; down `DownAsked`; left, right `PayOtherChoice` |
| `$51` | `AT_SHOP_NO` | confirm, cancel `PayCancel`; L `PageUpAsked`; R `PageDownAsked`; up `UpAsked`; down `DownAsked`; left, right `PayOtherChoice` |
| `$52` | `AT_SWAP_SECOND` | confirm `SwapConfirm`; cancel `SwapCancel`; up, down `SwapToFourth`; left, right `SwapToFirst` |
| `$53` | `AT_SWAP_THIRD` | confirm `SwapConfirm`; cancel `SwapCancel`; up, down `SwapToFirst`; left, right `SwapToFourth` |
| `$54` | `AT_SWAP_FOURTH` | confirm `SwapConfirm`; cancel `SwapCancel`; up, down `SwapToSecond`; left, right `SwapToThird` |
| `$55` | `AT_SWAP_FIRST` | confirm `SwapConfirm`; cancel `SwapCancel`; up, down `SwapToThird`; left, right `SwapToSecond` |

<!-- end of buttons -->

## Main page

Two rows of four words: arts, things, order, settings; equipment, strategy, status, saving. Left and right go through all eight in a ring, up and down change the row. Arts, equipment and status ask for a member first
(`Menu_AskMemberConfirm`, `C2:607D`): not an empty place; an absent member only for the status; for the arts not the members 4, 5 and 7, who have none. Saving is refused while bit 0 of `sceneFlags` is clear (`C2:5F12`):
the world maps and the places for it set it. The page also shows money, play time, `battlesFought` and the sum of the three food bags. HP and TP are in another colour when a quarter or less is left, but not at 0.

## Things

`bagThings` (`7E:8969`) and `bagCounts` (`7E:8AA9`) have 320 places: the low byte of the number, and the count in bits 0 to 3 with bit 8 of the number in bit 7. A kind has one place and at most 15 pieces. The searches (`Bag_Find`,
`C2:EB5A`, the lists of what fits or can be sold) look at the places 0 to 318 only; as there are 319 things, that is enough. A thing that comes in takes the first empty place, one that is used up leaves its place empty.
`recentItems` has the last eight kinds that came in; they are written in another colour.

**Confirm** (`Menu_ItemsConfirm`, `C2:25AD`) looks at the record of the thing:

- **It has a food value** (`Thing` +3): the question whether it goes into the food bags. The party must own one (bits 1 to 3 of `7E:1594`) that is not full.
- **It is equipment** (`Thing` `kind` not 0): who gets it. It must be one who can wear it (`Menu_GiveConfirm`, `C2:1EFC`: the bit of the member in the table `C4:305E` against `wearers`).
- **All others**: `Menu_UseThing` (`C6:E91B`) looks for it in `Menu_UsableThings` (`C6:F7FD`). What is not there does nothing.

<!-- things: written by tools/game/menupage.py -->

| Thing | Routine | |
|---|---|---|
| `$3D` | `Menu_UseHp60` | a member gets back 60 % of the HP. |
| `$3E` | `Menu_UseTp60` | 60 % of the TP. |
| `$3F` | `Menu_UseBoth60` | 60 % of both. |
| `$40` | `Menu_UseMoreTp10` | the most TP rises by 10 %. |
| `$41` | `Menu_UseMoreHp10` | the most HP rises by 10 %. |
| `$42` | `Menu_UseStrength2` | strength 2 more, up to 9999. |
| `$43` | `Menu_UseAgility2` | agility 2 more, up to 255. |
| `$45` | `Menu_UsePriceHalf` | priceFactor $80, half prices in the next shop. |
| `$66` | `Menu_UseLastHelp` | all HP, also for a dead member. |
| `$EC` | `Menu_UseRevive` | brings a dead member back with a quarter of the HP. |
| `$ED` | `Menu_UsePriceLow` | priceFactor $B3, 70 % in the next shop. |
| `$EF` | `Menu_UseTransmute` | from now on the cursor chooses what is changed (transmuting), in the window its name and how many are left. |
| `$F1` | `Menu_UseCure` | takes away poison, stone and paralysis. |
| `$F2` | `Menu_UseHp30` | 30 % of the HP. |
| `$F3` | `Menu_UseTp30` | 30 % of the TP. |
| `$F4` | `Menu_UseBoth30` | 30 % of both. |
| `$F5` | `Menu_UseMoreTp5` | the most TP rises by 5 %. |
| `$F6` | `Menu_UseMoreHp5` | the most HP rises by 5 %. |
| `$F7` | `Menu_UseStrength1` | strength 1 more. |
| `$F8` | `Menu_UseAgility1` | agility 1 more. |
| `$F9` | `Menu_UseFewBattles` | battleRate 1 for 500 steps. |
| `$FA` | `Menu_UseManyBattles` | battleRate $FF for 500 steps. |
| `$FB` | `Menu_UseFull` | all HP and TP. |
| `$10E` | `Menu_UseBattleRate` | opens the choice of how often battles come (state 8). It is not used up. |
| `$110` | `Menu_UsePriceLuck` | priceFactor 256 less the mean luck (Fighter luck) of the members who are there, at most $CC. It is not used up. |
| `$112` | `Menu_UseMusic` | opens the song page (state $0E) with song $50; keeps the song of before in oldSong. |
| `$12B` | `Menu_UseBlueLamp` | one step more blue for the colours of the map, up to 8; only on maps whose flag $0200 allows it, and never while bit 5 of scriptFlags is set. |
| `$12C` | `Menu_UseRedLamp` | one step more red, up to 8. |
| `$12D` | `Menu_UseGreenLamp` | one step more green, up to 8. |

<!-- end of things -->

- "60 %" is 6 x (most / 10), "30 %" 3 x (most / 10), without remainders, and never more than the most. +10 % and +5 % are a tenth and a twentieth, at least 1; own value, most and what is left rise alike. TP go up to 999, HP to 9999.
- What gives HP or TP is refused for a dead member, a stone (`ailments` 8 and 2) and one who has everything already, and the thing stays; strength and agility work on all. Member 4 has no TP. Lamps, `$10E`, `$110` and `$112` are not used up.
- The steps of `$F9` and `$FA` (`battleRateSteps`, 500) are counted on the maps; `$10E` sets the rate for good, but only where battles come by chance: elsewhere the steps of an earlier thing go on and then end it.
- `$EF` (`C2:25AD`): the next thing that is chosen becomes the one its record names (`becomes`); `$EF` and the old thing are one fewer. A thing without a successor is refused, and so is one of which 15 are there.

**Sorting** (`Menu_SortConfirm`, state 9): the nine signs are 0 the newest first, 1 what the menu can use, 2 by name (`Menu_LetterOrder`), 3 weapons, 4 body, 5 shield, head and arms, 6 jewels, 7 tools, 8 food. The sorts 3 to 8 put their kind in
front and leave the rest in its order (`Menu_SortTests`, `C2:CD2C`).

**Things of the story** (up from the signs): the bits of `keyItems`; they can only be looked at.

## Food bags

`foodBag1`, `foodBag2`, `foodBag3` hold 200, 2,000 and 20,000. `Menu_FoodConfirm` (`C2:1CB5`) fills the largest that the party owns first, then the next. What does not fit is lost. The
other side, food that becomes HP while the party walks, is not in the menus.

## Equipment

| Place | Field of `Fighter` | `kind` of the thing | A list is sorted by, "best" compares by |
|---|---|---|---|
| weapon | `worn` | 1 to 7 | attack + thrust for kinds 1 to 3, else attack; "best" always attack + thrust |
| body | `worn1` | 8 | defence |
| shield | `worn2` | 9 | evade |
| head | `worn3` | 10 | defence |
| arms | `worn4` | 11 | defence |
| two jewels | `accessory1`, `accessory2` | 12 | not sorted, not touched by "best" |

- **Put on** (`Bag_PutOn`, `C2:EBDE`): one less in the bag, what was worn goes into it; refused when 15 of the old thing are there. From the page of the things a jewel goes to the first of the two places that is empty, and
  to the first place when none is.
- **Take off** (`Menu_TakeOff`, `C2:64F8`): refused for an empty place, for the weapon of the member of kind 3 and with 15 of the thing in the bag.
- **Best** (`Menu_BestEquipment`, `C2:60E3`): for each of the five places the first of the list, if nothing is worn there or it is better than what is.
- After each change `Menu_Reckon` (`C2:65F8`) makes all values anew from the own ones and what is worn. HP and TP that are now above the most are cut.
- While the cursor rests on a thing, `Menu_PreviewThing` (`C2:CFF3`) puts it on for a moment and shows the values that rise and fall in two colours.
- Things `$10F` and `$4F` remember when they were put on (`heldSince`, `heldSinceB`).

## Arts and spells

**The hero** has four buttons: near, far, near with up, far with up (`artButtons`). The list of a button (`Menu_ListArts`, `C2:407F`) has the arts that are known (bit 0 of `knownArts`) and fit it: `Menu_ArtFlags` bit 0 near, bit 1 far. An art
that is made of two others can be chosen when both were used 100 times (`Menu_CheckPairArt`, `C2:4276`, counts in `artUses`).

**The others** have a list of spells, three in a row. The target button switches one off for the battles and on again (bit 7 of `knownSkills`). Confirm casts one here; only the member of kind 2 can,
only the spells of this table, and not as a stone, paralysed or dead. The cost comes from the record of the spell; with thing `$116` on it is two thirds, with `$50` half, at least 1 (`Menu_ReckonSpellCost`, `C2:2151`).

| Spell | Routine | HP or what it does, `lv` is the level of who casts |
|---|---|---|
| 0 | `Menu_DoHeal` | 100 + rnd(0-3) + 2 x lv |
| 3 | `Menu_DoHeal2` | 500 + rnd(0-15) + 8 x lv |
| 4 | `Menu_DoPoisonCure` | poison goes |
| 7 | `Menu_DoHeal3` | 2500 + rnd(0-31) + 32 x lv |
| 9 | `Menu_DoCure2` | poison, stone and paralysis go |
| 12 | `Menu_DoHealAll` | all: 800 + rnd(0-63) + 8 x lv |
| 16 | `Menu_DoHealAll2` | all: 1600 + rnd(0-127) + 32 x lv |
| 17 | `Menu_DoReviveSpell` | a dead member comes back with a quarter of the HP |

Arts and spells are learned by scripts, levels and use in battles, not in a menu.

## Status, name entry

L, R, left and right go through the members. Up and down scroll the arts of the hero. Confirm opens the name entry: a table of letters (`Menu_LetterRows`), six places, L and R turn nine rows. "At random" makes a name by the
rules in the header of `Menu_RandomName` (`C2:4502`). A name needs one letter; `Save_SpreadNames` copies it into the records. The same page opens for a new game.

## Order of the party

The page changes `battlePlaces`, the x of each member at the start of a battle, not who is first. Confirm picks a member up, left and right walk two pixels a frame between `$20` and `$E0`; coming within 16 pixels of another, the two change places,
but the member of kind 3 flies over all. Cancel takes all back to where they stood when it was picked up, "restore" to where they stood when the page was opened. While `storyPlace` is `$0402` there is a third word: the fifth
member changes with one of the others, never with the hero (`Menu_SwapConfirm`, `C2:4E93`).

## Strategy

Four orders for each of the places 1 to 3, kept in `strategy` of the record as 0 to 3. The hero has none. What they mean depends on the kind of the member, the texts `$EE40` + 4 for each kind say it. Confirm and cancel both keep the choice.

## Settings

| Line | Cell | Values | New game |
|---|---|---|---|
| speed of the texts | `textSpeed` `7E:13C9` | 1 to 5, frames for a letter | 3 |
| buttons confirm, cancel, menu, target | `confirmButton`, `cancelButton`, `menuButton`, `targetButton` `7E:0093-0099` | mask of the pad; a pressed button changes places with the one of the line | A `$0080`, B `$8000`, X `$0040`, Y `$4000` |
| sound | `30:7F0A` | 0 stereo, 1 mono, 2 surround; for all slots, not in a slot | 0 |
| notice in battles | `battleNotice` `7E:03C4` | 1 on, 0 off | 1 |
| target | `targetMode` `7E:05FB` | 2 automatic, 1 half, 0 by hand | 1 |
| voices of arts | `skillVoices` `7E:03C6` | 1 on, 0 off | 1 |
| other voices | `otherVoices` `7E:03C7` | 1 on, 0 off | 1 |
| linked arts, only with thing `$12E` | `linkedArts` `7E:0738` | 1 on, 0 off | 0 |
| upper colour of the windows | `windowColourTop` `7E:0200` | five bits each for red, green, blue | `$5100` |
| lower colour | `windowColourBottom` `7E:0202` | the same | `$0114` |

L, R and Start are fixed at `$20`, `$10` and `$1000`. All lines act at once; "restore" puts back what was there when the page was opened (`oldSettings`).

## Shops

A script opens one with the command `$43`: a kind (the title, text `$7544` + kind) and the number of the list, a word in `CB:2565` that counts from `CB:25D5`; the list ends with `$FFFF`. There are 56.

**Price** (`Shop_GetPrice`, `C2:3543`):

1. The price in the record of the thing. Things `$12F` to `$138` have none there: theirs is in `Shop_TownPrices` (`C2:3625`), a row for each value of `townPrices`, which the scripts of the towns set.
2. Selling: half of it, at least 1. Nothing else counts.
3. Buying: with `priceFactor` not 0, price x factor / 256, at least 1. The factors come from the things `$45` (`$80`), `$ED` (`$B3`) and `$110` (256 less the mean luck). It ends when the shop is left after something was bought or sold (`Shop_Leave`).

Buying takes at most 15 of a kind with those in the bag, and never more than there is money. Selling takes everything that has a price, in every shop: the table of what a kind of shop takes (`Shop_SellFilters`, `C2:34B8`) has ten times the same routine, and
the five that would choose are never called. No shop sells the ten goods; they come from scripts and are sold where they cost most.

## Inns

There is no page for them: a person's script asks, takes the money (10 to 70, a number in the script; many beds cost nothing) and starts scene 17, `Menu_RestAtInn` (`C4:53D5`); scene 18, `Menu_RestParty`
(`C4:5393`), is the same without the night. For each member who is there: all HP and TP, the ailments of bits 0 to 3 go, **and `luckOwn` becomes a new number from 0 to 255**.

## Saves

Three slots of `$A00` bytes at `B0:6100` (`saveSlots`), 2,394 of them used. `Save_Write` (`C0:E53B`) writes the parts in the order of the table, `Save_Load` (`C0:E28C`) reads them in the same order.
`Save_MemberFields` (`C0:E8F6`) and `Save_OtherFields` (`C0:E979`) name the cells: address, then 1 to 3 for so many bytes, or 0 and a number of bits. Bits are put side by side, the first in the lowest; whole bytes begin at the next byte.
`Save_Check` (`C0:E86C`) wants the sign, its own number, a length that is not 0 and the right sum. The sound settings lie outside of the slots, from `B0:7F00` on, and `saveSlot` (`B0:7F0D`) is the slot of the last time.
Loading reckons the values of the members anew, so attack, defence and the like are not in a slot.

`tools/game/saveslot.py` reads and changes such files.

<!-- save: written by tools/game/menupage.py -->

| At | Bytes | Cell | Name |
|---|---|---|---|
| 0 | 5 | - | sign: the bytes at `Save_Letters` |
| 5 | 1 | - | number of the slot, 0 to 2 |
| 6 | 2 | - | place of the checksum |
| 8 | 1 | `7E:00E2` | `playHours` |
| 9 | 1 | `7E:00E3` | `playMinutes` |
| 10 | 2 | `7E:0200` | `windowColourTop` |
| 12 | 2 | `7E:143D` | `battlesFought` |
| 14 | 1 | `7E:143F` | `battlesFought`+2 |
| 15 | 56 | `7E:07D1` | `memberNames` |
| 71 | 6 x 47 | `7E:6A91` | `members`, the fields of the second table for each |
| 353 | 216 | `7E:7091` | `knownArts` |
| 569 | 320 | `7E:8969` | `bagThings` |
| 889 | 320 | `7E:8AA9` | `bagCounts` |
| 1209 | 2 | `7E:1593` | `keyItems` |
| 1211 | 2 | `7E:1595` | `keyItems`+2 |
| 1213 | 16 | `7E:1503` | `keptChanges` |
| 1229 | 128 | `7E:1513` | `chestFlags` |
| 1357 | 64 | `7E:14C3` | `storyFlags` |
| 1421 | 96 | `7E:9D4B` | `scriptVariables` |
| 1517 | 768 | `7E:1800` | `knownElements` |
| 2285.0 | 3 bits | `7E:13C9` | `textSpeed` |
| 2285.3 | 6 bits | `7E:00E4` | `playSeconds` |
| 2286.1 | 6 bits | `7E:00E5` | `playFrames` |
| 2286.7 | 1 bit | `7E:1460` | `smallMapFlags` |
| 2287.0 | 1 bit | `7E:03C4` | `battleNotice` |
| 2287.1 | 2 bits | `7E:05FB` | `targetMode` |
| 2287.3 | 1 bit | `7E:03C6` | `skillVoices` |
| 2287.4 | 1 bit | `7E:03C7` | `otherVoices` |
| 2287.5 | 1 bit | `7E:0738` | `linkedArts` |
| 2287.6 | 1 bit | `7E:14AC` |  |
| 2288 | 2 | `7E:0093` | `confirmButton` |
| 2290 | 2 | `7E:0095` | `cancelButton` |
| 2292 | 2 | `7E:0097` | `menuButton` |
| 2294 | 2 | `7E:0099` | `targetButton` |
| 2296 | 1 | `7E:145C` | `mapSong` |
| 2297 | 2 | `7E:0202` | `windowColourBottom` |
| 2299 | 2 | `7E:1380` | `mapNumber` |
| 2301 | 1 | `7E:132E` | `frontCellX` |
| 2302 | 1 | `7E:1330` | `frontCellY` |
| 2303 | 3 | `7E:14B3` | `gold` |
| 2306 | 2 | `7E:002C` |  |
| 2308 | 2 | `7E:002E` |  |
| 2310 | 2 | `7E:135C` | `flightHeight` |
| 2312 | 1 | `7E:0728` | `artButtons` |
| 2313 | 1 | `7E:072A` | `artButtons`+2 |
| 2314 | 1 | `7E:0729` | `artButtons`+1 |
| 2315 | 1 | `7E:072B` | `artButtons`+3 |
| 2316 | 1 | `7E:03C5` | `battleKeepsSong` |
| 2317 | 2 | `7E:064F` | `battlePlaces` |
| 2319 | 2 | `7E:0651` | `battlePlaces`+2 |
| 2321 | 2 | `7E:0653` | `battlePlaces`+4 |
| 2323 | 2 | `7E:0655` | `battlePlaces`+6 |
| 2325 | 2 | `7E:0657` |  |
| 2327 | 2 | `7E:1474` | `recentItems` |
| 2329 | 2 | `7E:1476` | `recentItems`+2 |
| 2331 | 2 | `7E:1478` | `recentItems`+4 |
| 2333 | 2 | `7E:147A` | `recentItems`+6 |
| 2335 | 2 | `7E:147C` | `recentItems`+8 |
| 2337 | 2 | `7E:147E` | `recentItems`+10 |
| 2339 | 2 | `7E:1480` | `recentItems`+12 |
| 2341 | 2 | `7E:1482` | `recentItems`+14 |
| 2343 | 2 | `7E:1484` | `foodBag1` |
| 2345 | 2 | `7E:1486` | `foodBag2` |
| 2347 | 2 | `7E:1488` | `foodBag3` |
| 2349 | 1 | `7E:148A` | `itemsTop` |
| 2350 | 1 | `7E:148B` | `battleRate` |
| 2351 | 2 | `7E:148C` | `battleRateSteps` |
| 2353 | 1 | `7E:148E` | `priceFactor` |
| 2354 | 2 | `7E:14A5` | `storyPlace` |
| 2356 | 2 | `7E:14A7` | `stepsWalked` |
| 2358 | 1 | `7E:0946` | `enemiesDoubled` |
| 2359 | 1 | `7E:13C3` | `savedPicture` |
| 2360 | 2 | `7E:14A9` | `heroTitles` |
| 2362 | 1 | `7E:14AB` | `heroTitle` |
| 2363 | 2 | `7E:14AD` | `heldSince` |
| 2365 | 2 | `7E:14AF` | `heldSinceB` |
| 2367 | 27 | - | nothing: 14 fields without an address |
| 2394 | 1 | - | checksum: with it the sum of all bytes is 0 |

| In a member | Bytes | Field | Name |
|---|---|---|---|
| 0.0 | 4 bits | `+$01` | `kind` |
| 0.4 | 2 bits | `+$B2` | `strategy` |
| 0.6 | 1 bit | `+$D1` | `absent` |
| 0.7 | 2 bits | `+$AB` | `spellList` |
| 1.1 | 5 bits | `+$1B` | `ailments` |
| 2 | 2 | `+$3B` | `hpOwn` |
| 4 | 2 | `+$3D` | `hpMax` |
| 6 | 2 | `+$3F` | `hp` |
| 8 | 2 | `+$41` | `tpOwn` |
| 10 | 2 | `+$43` | `tpMax` |
| 12 | 2 | `+$45` | `tp` |
| 14 | 1 | `+$47` | `level` |
| 15 | 2 | `+$50` | `strength` |
| 17 | 1 | `+$56` | `defenceOwn` |
| 18 | 1 | `+$5B` | `agilityOwn` |
| 19 | 1 | `+$5D` | `luckOwn` |
| 20 | 1 | `+$62` | `evadeOwn` |
| 21 | 1 | `+$67` | `accuracyOwn` |
| 22 | 2 | `+$7B` | `worn` |
| 24 | 2 | `+$7D` | `worn1` |
| 26 | 2 | `+$7F` | `worn2` |
| 28 | 2 | `+$81` | `worn3` |
| 30 | 2 | `+$83` | `worn4` |
| 32 | 2 | `+$85` | `accessory1` |
| 34 | 2 | `+$87` | `accessory2` |
| 36 | 3 | `+$89` | `experience` |
| 39 | 1 | `+$D2` | `kindAway` |
| 40 | 1 | `+$C9` | `artPlaces` |
| 41 | 2 | `+$C9` | `artPlaces` |
| 43 | 2 | `+$C9` | `artPlaces` |
| 45 | 2 | `+$C9` | `artPlaces` |

<!-- end of save -->

`7E:14AC` is saved, but nothing else reads or writes it.

## Title and new game

`Title_Boot` (`C0:BF73`) follows the reset, `Title_Restart` (`C0:BFDE`) is the loop: words and pictures, `Title_Run` (`C0:79DC`), then what was chosen: 0 new game, 1 load, 2 sound test, 3 nothing for 7,200 frames, which shows a fight
(`Title_RunShow`) and a flight (`Title_RunFlight`). A button ends the show early. The cursor begins on "load" when a slot holds a game.

- **New game**: the settings above, the name entry for the hero, the first battle and the flight with the names (`Title_RunOpening`), then the first map.
- **Harder enemies**: when A, X, B and Y are held together, and nothing else, while a word is chosen, `enemiesDoubled` becomes 1 with effect `$103`. It is saved.
- **Load** opens page 9: `Menu_LoadTake` (`C2:5283`) takes only a slot whose sum is right.
- **Sound test** (`SoundTest_Run`, `C0:C4FF`): songs 2 to 65, effects 0 to `$126`, echo, order, rounds, volumes, pitch, tempo, speed and the nine values of the curve of loudness.

## Faults of the original

Played in `menuplay.py faults` and `load`, if nothing else is said.

| Where | What happens | How to see it |
|---|---|---|
| `Menu_DoLastHelp` `C6:EFE8` | Thing `$66` is let through for a stone (bit 1), but clears the bits 2 and 3 (`and #$F3`). The HP are full, the thing is gone, the member stays a stone | use it on a petrified member |
| `Menu_LightMap` `C6:EA92` | Each part of a colour is made from `fullColours` instead of the last result. With two lamps lit only one shows: red before green before blue | light the blue and the red lamp on a dark map |
| `Save_MemberFields` `C0:E967` | The four words of `artPlaces` should be saved, but the list names the first one four times. After loading the lists of three buttons of the hero begin at the top | choose arts far down in all four lists, save, load |
| `Menu_StrategyTake` `C2:5513` | Cancel keeps the order under the cursor, like confirm | change an order, press cancel |
| `Menu_FoodConfirm` `C2:1CB5` | What does not fit into the bags is lost without a word | put food into a bag with little room |
| `Menu_BattlesConfirm` `C2:23DA` | `$10E` on a map without battles does not clear the steps of `$F9` or `$FA`: the choice ends with them (`menuplay.py things`) | use `$F9`, then `$10E` in a town |
| `Shop_SellFilters` `C2:34B8` | Every shop buys everything; five routines for kinds of shops are there and unused | sell a weapon where food is sold |
| `Menu_DescribeThing` `C2:C9AB`, `C9C9`, `C9F4` | "At least 2" is asked of the upper half of a byte without moving it down, so 1, which means double harm, shows the sign for protection. No thing has a 1 there; played with changed data | give a body armour `against1 = 1` in `things.toml` and look at its values among the things |
| `SoundTest_Shuffle` `C0:D196` | The exchanges reach only the first 30 places (the random number has five bits), so in the order by chance the songs 32 to 65 come last, one after the other; read, not played | let the order by chance run past 30 songs |
| `Title_Restart` `C0:BFDE`, `SoundTest_Reset` `C0:CF8E` | The levels of the curve of loudness go to the places 0, 2 ... 18 of the sound chip, but its places are 0, 4 ... 32; read, not played | the curve differs from the settings until it is changed by hand |
