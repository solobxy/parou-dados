# Falas originais dos agentes do TURF (inglês). Ordem fixa: é a ordem em que são ditas no ficheiro de cada agente.
KEYS = ["select","c","q","e","x","ult_ready","kill1","kill2","ace","round1","round2","plant","defuse","spotted","ping","death","clutch","victory","defeat"]
V = {
 "kovac": ("yE92kjHV7JLsMwRaRjeg", "[calm]", [
  "Kovac. Give me a target and a clock.", "Beacon down. Move with it.", "Canister out. Floor's hot.", "Cover going in.",
  "[deep voice] Lance is marked. Clear the area.", "Orbital lance is ready. Point me at something.", "One less problem.", "Demolished.",
  "[satisfied] Structure collapsed. Every last one.", "Same as always. Plan it, then break it.", "Check your corners. I'll handle the walls.",
  "Charge is set. Hold the line.", "Disarming. Keep them off me.", "Enemy, right there.", "Pressure here.", "[pained] Ugh... down.",
  "Just me, then. Fine.", "Clean work. Nothing left standing.", "[sighs] We rebuild. We always rebuild."]),
 "hemlock": ("36vXZVpHB6kztsgZIQYZ", "[coldly]", [
  "Hemlock. Try not to breathe in.", "Acid on the floor.", "Haze orb. Don't stand in it.", "Veil's up. They see nothing.",
  "Hollowmarsh. Breathe deep, if you dare.", "My marsh is ready to flood.", "Reaction complete.", "Another sample.",
  "The experiment is over. Total elimination.", "Keep your mask close and your aim closer.", "Every cloud is a dead end. Use them.",
  "Planting. Cover me.", "Defusing. Stay sharp.", "Contact, there.", "Gas here.", "[gasps] Contaminated...",
  "Alone. Good. Fewer variables.", "Results confirmed. We win.", "[sighs] Failed batch. Adjust the formula."]),
 "nyx": ("3YXAuwCx7wB8kSkKCqsu", "[softly]", [
  "Nyx. I'll decide what they see.", "[whispers] Slipping through.", "Lights out ahead.", "Shadow, placed.",
  "[whispers] Nightfall. They'll never know where.", "Nightfall is ready.", "Gone dark.", "Erased from the map.",
  "[whispers] The whole map is mine now.", "Stay in the dark with me.", "Let them guess. I'll draw the lines.",
  "Planting in the shadows.", "Defusing. Quietly.", "Enemy there.", "Watch this shadow.", "[gasps] The light...",
  "[whispers] Just me and the dark.", "The night belongs to us.", "[sighs] Even maps get it wrong."]),
 "static": ("cymHWdiF8WjUCg6vvFxx", "[raspy]", [
  "Static on the line. I'm listening.", "Tripline set. Step on it, pal.", "Cage out. Short smoke.", "Watcher's live.",
  "Echo Theft. I hear every one of you.", "Got my ears on. Echo's ready.", "Signal lost.", "Off the air.",
  "[amused] That's a full blackout. Station's mine.", "Keep the chatter clean. I'll catch the rest.", "Nobody walks my side without me knowing.",
  "Planting. Keep the frequency clear.", "Defusing. Don't let them jam me.", "Got one, right there.", "Listen here.", "[groans] Static...",
  "One channel left. Mine.", "And that's the broadcast. We win.", "[sighs] Bad reception. We'll tune it."]),
 "sola": ("b8gbDO0ybjX1VA89pBdX", "[confident]", [
  "Sola. I've already seen the site.", "Drone up. Scouting ahead.", "Shock arrow, incoming.", "Sight arrow. Watch the readout.",
  "[excited] Lancefall! Nowhere to hide!", "Lancefall is ready. Let's go.", "Spotted, and dropped.", "Clean line.",
  "[excited] Whole squad, down! Did you see that?", "I'll scout. You just follow the pings.", "Eyes up, team. Fast and clean.",
  "Planting now!", "Defusing. Cover me!", "Enemy spotted!", "Going here.", "[pained] Argh, I'm down!",
  "Last one up? Fine. I like a solo run.", "[happy] Fastest lap of the day. We win!", "[sighs] Crashed. Next race is ours."]),
 "bram": ("jhBzyKbsdeM6F66SZCaK", "[warmly]", [
  "Bram. Nobody's dying on my watch.", "Wall going up.", "Drag orb. Slow them down.", "Patching you up.",
  "Second wind. Up you get.", "I can bring someone back.", "Should've stayed home.", "That's another one.",
  "[proud] Every one of them. And we all walk out.", "Stay close. I've got the walls and the bandages.", "Play it safe. I'll keep you breathing.",
  "Planting. Watch my back.", "Defusing. Hold them off.", "Enemy, over there.", "Hold here.", "[groans] Ah... patch me...",
  "Just me. Right then.", "Everyone home. That's a win.", "[sighs] We lost this one. Patch up and go again."]),
 "kairo": ("IFeCtZxfT5JDihOgQeYQ", "[confident]", [
  "Kairo. Try to keep up.", "[shouting] Mist, now!", "[excited] Going up!", "[shouting] Dash!",
  "[intense] Edgestorm. Who's first?", "Blades are ready. Let's run.", "Too slow.", "Delivered.",
  "[laughs] Five deliveries, zero returns!", "First in, last out. Like always.", "Move fast, think faster.",
  "Planting, quick!", "Defusing, cover me!", "Enemy right there!", "Going in here.", "[pained] Agh! They got me.",
  "Me against all of you? Perfect.", "[happy] Fastest courier in the city. We win!", "[sighs] Missed the drop. Next time."]),
 "igna": ("yX1d4od5qd09pvOQx88H", "[playful]", [
  "Igna. Let's light it up.", "Curtain's up!", "Look at the light!", "Kindling!",
  "[mischievously] Rekindle. Try to keep me down.", "Rekindle is ready. I'm not done yet.", "Burned.", "Too hot for you?",
  "[laughs] The whole crowd! Encore!", "Showtime, everyone. Let's give them a show.", "Stay warm. I'll handle the fire.",
  "Planting. Keep the stage clear.", "Defusing. Don't let them burn me.", "Enemy there!", "Burn this spot.", "[gasps] My fire...",
  "Solo act. Even better.", "[happy] Standing ovation. We win!", "[sighs] Rough show. The next one burns brighter."]),
 "riot": ("BOJvo8WJ82GISb40oWi9", "[excited]", [
  "Riot! Earplugs in, everyone!", "Kick pack, wheee!", "Cluster charge, heads up!", "Rollie's off! Go get 'em!",
  "[shouting] Grand finale! Everybody DOWN!", "My big rocket's ready. Oh, this is gonna be LOUD.", "Boom!", "Kaboom, baby!",
  "[laughs harder] Everybody blew up! Best day ever!", "Let's make some noise!", "Doors? Walls? I'll make my own.",
  "Planting! Watch it go!", "[sighs] Defusing. Ugh, the quiet part.", "Enemy! Right there!", "Blow this up.", "[shouting] Ow! Not cool!",
  "Just me? Time to get REAL loud.", "That was LOUD! We win!", "[sad] Fizzled out. Next round goes boom."]),
 "tecton": ("U4Y0Z2HmYcQYMkJB8hrg", "[calm]", [
  "Tecton. I'll hear them coming through the stone.", "Charge on the wall. Three blasts.", "Flare going through.", "Rift line, sending it.",
  "[shouting] Upheaval! The ground's coming up!", "Ground's ready to shake.", "Buried.", "Another one in the rubble.",
  "[deep voice] Whole site's caved in. Every one of 'em.", "Listen to the ground. It always talks.", "Walls won't save them. Not from me.",
  "Planting. Keep 'em off.", "Defusing. Hold steady.", "Enemy, there.", "Shake this spot.", "[groans] Rockfall...",
  "Just me and the rock.", "Solid ground. We win.", "[sighs] Cave-in. We dig out next time."]),
}
# Faro e Saba (09/12): falas escritas, vozes ainda por gerar no ElevenLabs (voz por escolher: None)
V["faro"] = ("i7oCeRHIZbW2A6cmVWY9", "[calm]", [
  "Faro. Keep your heads down. I'll keep the light on.", "Undertow. Wade through that.", "Lamp sweep, eyes down!", "Lighthouse is lit.",
  "[deep voice] Gale warning! Hold on to something.", "Storm's coming. Gale's ready.", "Spotted. Sunk.", "Another one off the rocks.",
  "[satisfied] Whole crew, gone under. Calm seas.", "Thirty winters on that rock. This is nothing.", "Watch the beam. It never lies.",
  "Planting. Keep the shore clear.", "Defusing. Watch my back.", "Enemy, in the light.", "Light this spot.", "[groans] Lights... out.",
  "Just me and the tide.", "Safe harbour. We win.", "[sighs] Rough waters. We sail again."])
V["saba"] = ("85DL3i4Z7PIWbcOYSlQl", "[warmly]", [
  "Saba. Stay calm, and they won't sting you.", "Hive is set.", "Swarm jar, heads up!", "Smoke going down.",
  "[intense] Queen's Court! Stay close to me.", "The queen is ready to fly.", "Stung.", "One less in the field.",
  "[laughs] The whole hive got them!", "Move slow. Breathe easy. Like with the bees.", "Every flower has a guard. That's me.",
  "Planting. Keep the swarm off me.", "Defusing. Cover me.", "Enemy, right there!", "Swarm this spot.", "[gasps] My bees...",
  "Alone? The hive is never alone.", "[happy] Sweet. We win.", "[sighs] Bad season. Next one blooms."])
# Suzu e Caju (10/12): vozes da biblioteca do ElevenLabs (Haruno, calma e grave; John, jovem com sotaque brasileiro)
V["suzu"] = ("b02kNc4YmZR6NvjjXr2a", "[calm]", [
  "Suzu. Walk softly. I will hear you anyway.", "Gravel down. Let them run.", "Charm is hung. Stay close to it.", "The bell is set.",
  "[intense] Listen. The great bell rings!", "The great bell is ready.", "Silenced.", "One less footstep.",
  "[satisfied] The garden is quiet again. Every one of them.", "Breathe slow. Listen first, then move.", "Let them make the noise. We wait.",
  "Planting. Keep the path clear.", "Defusing. Guard my back.", "Enemy, right there.", "Listen here.", "[pained] The bell... stops.",
  "Alone. Then I listen harder.", "[softly] A quiet garden. We win.", "[sighs] We rake the stones and start again."])
V["caju"] = ("hmNxn5nW9Qicr2TLOZpg", "[excited]", [
  "Caju! Come on, let's play the roda!", "Sand in your eyes!", "Meia-lua!", "Rasteira!",
  "[shouting] The roda is open! Who wants to play?", "The roda is ready. Let's dance.", "Too slow, friend.", "Didn't see that one coming, huh?",
  "[laughs] Everybody down! What a game!", "Stay light on your feet. Never stand still.", "Smile, move, strike. Like always.",
  "Planting! Keep them busy!", "Defusing, cover me!", "Enemy, right there!", "Over here!", "[pained] Argh... you got me.",
  "Just me? Okay. Let's dance.", "[happy] Beautiful game! We win!", "[sighs] Lost the rhythm. The next one is ours."])
def script(agent):
    vid, dflt, lines = V[agent]
    out = []
    for l in lines:
        out.append(l if l.startswith('[') else f"{dflt} {l}")
    return "\n\n[long pause]\n\n".join(out)
if __name__ == '__main__':
    import json
    for a in V: assert len(V[a][2]) == len(KEYS), a
    V = {a: v for a, v in V.items() if v[0]}   # só as que já têm voz escolhida
    tot = 0
    for a in V: s = script(a); tot += len(s); print(a, len(s))
    print('total', tot)
    json.dump({a: script(a) for a in V}, open('scripts.json', 'w'), indent=1)
