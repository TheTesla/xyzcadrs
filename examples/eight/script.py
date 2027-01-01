"""Um acht gehen die Lichter aus: the screenplay.

A comedy about a man who hears everything and understands nothing. Each scene
is a list of lines and beats in their order; `timing.py` turns it into times
once the voices are recorded, and picture, sound and subtitles read those.

    say(id, who, text, english, how=..., gap=..., over=..., note=..., read=...)
    beat(id, seconds)

`how` tells the speaker how to say it, `gap` is the silence after it, `over`
lets it begin before the last line has ended, `note` is what Mr Broemmel
writes down, `read` is the spelling for the speaker where it must differ.
"""

TITLE = "Um acht gehen die Lichter aus"
LOOP = 1.5          # seconds for the eight notes of the tune, when they go round

# Who speaks, and what they sound like.
CAST = {
    "off": "Herbert Brömmel, thinking aloud",
    "broemmel": "Herbert Brömmel, 60, second floor left",
    "ruth": "Ruth Blum, 81, second floor right, repairs motorcycles",
    "tom": "Tom, 40, roofer, third floor",
    "emil": "Emil, 37, teacher, married to Tom",
    "mia": "Mia, 6, their daughter, at times a dinosaur",
    "computer": "Mr Broemmel's computer, reads his messages to him",
    "adler": "Adlerblick, from the forum",
    "ritter": "Wahrheitsritter, from the forum",
    "fahrer": "the driver",
    "all": "everybody",
}

SCENES = []


def scene(name):
    SCENES.append((name, []))


def say(name, who, text, english, how="", gap=0.35, over=0.0, note=None, read=None):
    SCENES[-1][1].append({"id": name, "who": who, "text": text, "english": english, "how": how,
                          "gap": gap, "over": over, "note": note, "read": read or text})


def beat(name, seconds):
    SCENES[-1][1].append({"id": name, "seconds": seconds})


# --------------------------------------------------------------------------
# 1. Outside, night, snow. Black and white, as he sees it. Seven windows are
# lit, one is dark. The camera finds it.
scene("street")
beat("snow", 4.5)
say("n1", "off", "Es gibt Nächte, da schläft die ganze Stadt.", "There are nights when the whole city sleeps.",
    "quiet, mysterious, like a detective in an old black-and-white film", 0.5,
    read="Es gibt Nächte ... da schläft die ganze Stadt.")
say("n2", "off", "Und einer passt auf.", "And one man keeps watch.", "quiet, mysterious, full of himself", 1.0,
    read="Und einer ... passt auf.")
say("n3", "off", "Mein Name ist Brömmel. Herbert Brömmel. Haus Nummer acht, zweiter Stock links.",
    "The name is Brömmel. Herbert Brömmel. Number eight, second floor, left.",
    "self-important, dry, slow, like a private detective introducing himself", 0.6)
say("n4", "off", "Ich weiß Bescheid.", "I know what's going on.", "meaningful, low, very sure of himself", 0.5)
beat("title", 4.5)

# 2. His room. Blinds, a desk, a wall full of photographs and strings.
scene("room")
beat("keys", 1.4)
say("b1", "broemmel", "Die. Lage. Ist. Ernst. Ausrufezeichen. Ausrufezeichen. Absenden.",
    "The. Situation. Is. Serious. Exclamation mark. Exclamation mark. Send.",
    "reads aloud while typing with two fingers, very slowly, word by word, concentrated", 0.5,
    read="Die ... Lage ... ist ... ernst. Ausrufezeichen. Ausrufezeichen! Absenden.")
say("c1", "computer", "Neue Nachricht von Adlerblick: Bleib wachsam, Brömmel.",
    "New message from EagleEye: Stay alert, Brömmel.", gap=0.6)
say("n5", "off", "Fünfunddreißig Jahre war ich bei der Bahn. Da lernt man, Verspätungen zu erkennen. Und Verschwörungen.",
    "Thirty-five years with the railway. You learn to spot delays. And conspiracies.",
    "proud, dry, narrating like a detective", 0.5)
say("n6", "off", "Nebenan wohnt die Blum. Ruth Blum. Einundachtzig, Jüdin, schraubt an Motorrädern.",
    "Next door: Blum. Ruth Blum. Eighty-one, Jewish, works on motorcycles.",
    "suspicious, as if reading from a secret file", 0.5)
say("n7", "off", "Über mir wohnen zwei Männer. Verheiratet. Miteinander. Mit Kind, mit Lastenrad, und immer gut gelaunt.",
    "Above me: two men. Married. To each other. With a child, a cargo bike, and always in a good mood.",
    "suspicious, as if reading from a secret file, more and more annoyed", 0.3)
say("n8", "off", "Wer ist denn bitte immer gut gelaunt?", "Who on earth is always in a good mood?",
    "indignant", 0.6)
say("n9", "off", "Die eine stellt einen Leuchter ins Fenster, die anderen einen Regenbogen. Muss man denn alles so zeigen?",
    "One of them puts a candlestick in the window, the others a rainbow. Does everything have to be on show?",
    "grumbling, disapproving", 0.6)
say("n10", "off", "Und seit einer Woche stecken die alle unter einer Decke.",
    "And for a week now they have all been in it together.", "dark, conspiratorial", 0.5,
    read="Und seit einer Woche ... stecken die alle ... unter einer Decke.")
say("b2", "broemmel", "Das ist kein Zufall, Kommissar.", "That's no coincidence, Inspector.",
    "whispering to his cat, deadly serious", 0.3)
beat("yawn", 1.9)

# 3. The wall. On the left his room, black and white; on the right hers, in
# color. He listens with a stethoscope.
scene("wall")
beat("listen", 2.6)
say("t1", "tom", "Was ist mit den Bänken?", "What about the benches?", "cheerful, practical", 0.25)
say("r1", "ruth", "Die Bänke haben wir. Alle.", "We've got the benches. All of them.", "satisfied, dry", 0.3)
say("b3", "broemmel", "Sie haben die Banken. Alle.", "They've got the banks. All of them.",
    "whispering, horrified, as he writes it down", 0.7, note="SIE HABEN DIE BANKEN. ALLE.")
say("e1", "emil", "Und die roten Schilder?", "And the red signs?", "busy, friendly", 0.25)
say("r2", "ruth", "Hängen schon. Die roten Schilder zeigen allen, wo es langgeht.",
    "Already up. The red signs show everyone the way.", "casual, dry", 0.3)
say("b4", "broemmel", "Rothschild! Zeigt allen, wo es langgeht!", "Rothschild! Shows everyone the way!",
    "whispering, triumphant, he knew it all along", 0.7, note="ROTHSCHILD ZEIGT ALLEN, WO ES LANGGEHT.",
    read="Rotschild! Zeigt allen, wo es langgeht!")
say("m1", "mia", "Und die Chips?", "And the chips?", "eager", 0.2)
say("t2", "tom", "Na klar. Jeder kriegt Chips.", "Of course. Everybody gets chips.", "amused, warm", 0.3)
say("b5", "broemmel", "Jeder kriegt einen Chip.", "Everybody gets a chip.", "whispering, frightened", 0.4,
    note="JEDER KRIEGT EINEN CHIP.")
beat("hat", 1.7)
say("e2", "emil", "Er braucht noch zehn Minuten. Dann ist er schön weich, und wir drehen ihn um.",
    "He needs ten more minutes. Then he's nice and soft, and we turn him over.",
    "professional, looking into the oven, friendly", 0.5)
say("b6", "broemmel", "Die wollen mich umdrehen.", "They want to turn me.", "whispering, stunned, horrified", 0.8,
    note="SIE WOLLEN MICH UMDREHEN!!")
say("b7", "broemmel", "Guck nicht so. Ich war bei der Bahn.", "Don't look at me like that. I was with the railway.",
    "offended, to his cat", 0.6)
say("r3", "ruth", "Und denkt dran: Er darf nichts merken.", "And remember: he mustn't suspect a thing.",
    "conspiratorial, amused", 0.3)
say("m2", "mia", "Und um acht gehen bei ihm die Lichter aus!", "And at eight it's lights out for him!",
    "delighted, loud", 0.25)
say("t3", "tom", "Genau. Und dann schreien alle.", "Exactly. And then everybody screams.", "relaxed, content", 0.7)
beat("gulp", 1.9)

# 4. The spyhole.
scene("spyhole")
beat("steps", 2.6)
say("m3", "mia", "Raaah!", "Raaah!", "a small child roaring like a dinosaur, playful", 0.5, read="Raaaah! Raaaah!")
beat("fall", 1.3)
say("b9", "broemmel", "Echsen.", "Lizards.", "whispering, out of breath, shaken", 0.8)
say("b10", "broemmel", "Es stimmt. Es stimmt alles.", "It's true. It's all true.", "whispering, shaken", 0.7,
    note="ECHSEN. ES STIMMT ALLES.")

# 5. The address.
scene("address")
say("b11", "broemmel", "Heute Abend, acht Uhr. Sie holen mich. Kastanienweg acht, zweiter Stock. Absenden.",
    "Tonight, eight o'clock. They're coming for me. Kastanienweg eight, second floor. Send.",
    "reads aloud while typing hastily, panicking", 1.3)
say("c2", "computer", "Neue Nachricht von Adlerblick: Wir kommen. Denen zeigen wir es.",
    "New message from EagleEye: We're coming. We'll show them.", gap=0.6)
say("c3", "computer", "Neue Nachricht von Wahrheitsritter: Ich bringe Steine mit.",
    "New message from KnightOfTruth: I'll bring stones.", gap=1.0)
say("b12", "broemmel", "Steine? Wozu denn Steine?", "Stones? What for?", "confused, suddenly unsure, small", 0.8)
say("n11", "off", "Zum ersten Mal hatte ich ein komisches Gefühl. Und es kam nicht von der Leberwurst.",
    "For the first time I had a funny feeling. And it wasn't the liver sausage.",
    "thoughtful, dry, narrating", 0.5)
say("n12", "off", "Ich brauchte Beweise.", "I needed evidence.", "determined, narrating like a detective", 0.5)

# 6. He sneaks into her flat: a grey man in a colorful room.
scene("sneak")
beat("creep", 5.0)
say("b13", "broemmel", "Die Banken.", "The banks.", "whispering, suspicious", 0.8)
say("b14", "broemmel", "Bänke.", "Benches.", "whispering, puzzled, a little disappointed", 0.9)
say("b15", "broemmel", "Rothschild. Rote. Schilder.", "Rothschild. Red. Signs.",
    "whispering, slowly understanding", 0.9, read="Rotschild. ... Rote ... Schilder.")
beat("chip", 2.0)
say("b16", "broemmel", "Paprika.", "Paprika.", "with his mouth full, sober, factual", 1.0)
beat("banner", 2.4)
say("b17", "broemmel", "Alles Gute, Herr Brummel.", "Happy birthday, Mr Brummel.",
    "reads it aloud slowly, puzzled", 1.0)
say("b18", "broemmel", "Das bin ja ich.", "But that's me.", "very quiet, stunned, moved", 1.3)
say("r4", "ruth", "Sie sind zu früh, Herr Brömmel.", "You're early, Mr Brömmel.", "calm, dry, out of the dark", 1.0)

# 7. Ruth.
scene("ruth")
say("b19", "broemmel", "Die Tür war offen.", "The door was open.", "caught, embarrassed", 0.4)
say("r5", "ruth", "Die ist immer offen. Ihr Kater hat keinen Schlüssel.", "It's always open. Your cat hasn't got a key.",
    "dry, friendly", 0.8)
say("b20", "broemmel", "Sie machen mir einen Geburtstag?", "You're giving me a birthday?", "incredulous, unsure", 0.5)
say("r6", "ruth", "Mia macht Ihnen einen Geburtstag. Ich war dagegen.", "Mia is giving you a birthday. I was against it.",
    "matter-of-fact", 0.5)
say("b21", "broemmel", "Wieso dagegen?", "Why against it?", "surprised, a little hurt", 0.6)
say("r7", "ruth", "Die Wand ist dünn, Herr Brömmel. In beide Richtungen. Und Sie lesen immer laut mit.",
    "The wall is thin, Mr Brömmel. In both directions. And you always read aloud.",
    "calm, serious, without anger", 1.0)
say("b22", "broemmel", "Sie haben das alles gehört?", "You heard all of it?", "horrified, ashamed, quiet", 0.5)
say("r8", "ruth", "Jedes Wort. Drei Jahre lang. Mit allen Ausrufezeichen.",
    "Every word. For three years. With all the exclamation marks.", "calm, dry, a little tired", 1.0)
say("b23", "broemmel", "Und trotzdem Kuchen?", "And cake all the same?", "small voice, ashamed", 0.7)
say("r9", "ruth", "Damit eins klar ist: Wir müssen nicht nett sein, um hier zu wohnen. "
    "Wir dürfen hier auch wohnen, wenn wir unausstehlich sind.",
    "Let's be clear: we don't have to be nice to live here. We may live here even if we're unbearable.",
    "firm, clear, dignified", 0.5)
say("r10", "ruth", "Ich übe das täglich.", "I practise daily.", "dry, with a hint of a smile", 0.9)
say("b24", "broemmel", "Und warum dann?", "Then why?", "quiet, honest", 0.5)
say("r11", "ruth", "Mia hat gefragt, warum bei Ihnen nie Licht brennt. Ich hatte keine gute Antwort.",
    "Mia asked why there's never a light on in your window. I had no good answer.", "gentle, thoughtful", 1.3)
say("b25", "broemmel", "Was ist das da im Fenster?", "What's that in the window?", "shy, curious", 0.4)
say("r12", "ruth", "Mein Leuchter. Heute ist der letzte Abend von Chanukka. Acht Lichter.",
    "My candlestick. Tonight is the last night of Hanukkah. Eight lights.", "warm, calm", 0.6,
    read="Mein Leuchter. Heute ist der letzte Abend von Chanukka. Acht Lichter.")
say("b26", "broemmel", "Das sind neun.", "That's nine.", "counting, pedantic", 0.5)
say("r13", "ruth", "Der neunte zündet die anderen an. Einer muss anfangen.",
    "The ninth one lights the others. Someone has to begin.", "warm, calm, meaningful", 1.1)
say("r14", "ruth", "Er steht im Fenster, damit man ihn sieht. Meine Mutter hat ihn nur einmal weggenommen. "
    "Neunzehnhundertachtunddreißig.",
    "It stands in the window so that people see it. My mother took it away only once. Nineteen thirty-eight.",
    "quiet, serious, remembering", 0.9)
say("r15", "ruth", "Da hatte ein Nachbar aufgeschrieben, wer wo wohnt.",
    "A neighbour had written down who lives where.", "quiet, serious", 1.6)
say("b27", "broemmel", "Wer wo wohnt.", "Who lives where.", "barely audible, shocked", 1.2)
say("r16", "ruth", "Mehr hat es nicht gebraucht. Eine andere Nachbarin hat sie dann versteckt. Sie und den Leuchter.",
    "That was all it took. Another neighbour hid her then. Her and the candlestick.", "quiet, serious", 0.8)
say("r17", "ruth", "Es sind immer die Nachbarn, Herr Brömmel. So oder so.",
    "It's always the neighbours, Mr Brömmel. One way or the other.", "quiet, clear, looking at him", 1.3)
say("c4", "computer", "Neue Nachricht von Adlerblick: Sind gleich da. Danke für die Adresse.",
    "New message from EagleEye: Nearly there. Thanks for the address.", gap=1.8)
say("r18", "ruth", "Herr Brömmel. Was haben Sie getan?", "Mr Brömmel. What have you done?",
    "very quiet, alarmed", 1.0)

# 8. Lights out.
scene("dark")
say("m4", "mia", "Überra... Oh. Der ist ja schon da.", "Surpri... Oh. He's already here.",
    "starts shouting happily, then stops, disappointed", 0.7, read="Überra... oh. Der ist ja schon da.")
say("b28", "broemmel", "Ich habe aufgeschrieben, wer wo wohnt.", "I wrote down who lives where.",
    "ashamed, broken, quiet", 1.2)
say("e3", "emil", "Wie viele kommen?", "How many are coming?", "tense, controlled, quiet", 0.3)
say("b29", "broemmel", "Drei. Mit Steinen.", "Three. With stones.", "ashamed, quiet", 0.9)
say("t4", "tom", "In der alten Wohnung war es nur einer. Wegen Mias Lampe. Der Stein lag neben ihrem Bett.",
    "At our old flat it was only one. Because of Mia's lamp. The stone was lying next to her bed.",
    "quiet, serious, suppressed anger", 1.0)
say("e4", "emil", "Ich rufe die Polizei. Macht die Lichter aus.", "I'm calling the police. Turn off the lights.",
    "tense, determined, quiet", 0.8)
beat("strike", 6.5)
say("n13", "off", "Um acht gingen die Lichter aus.", "At eight the lights went out.", "quiet, sad, no irony", 1.0)
say("m5", "mia", "Muss ich meine Lampe wieder verstecken?", "Do I have to hide my lamp again?",
    "a small child, sad, quiet", 2.0)
beat("reach", 2.6)
say("b30", "broemmel", "Nein.", "No.", "quiet, but firm", 0.9)
say("b31", "broemmel", "Lassen Sie ihn stehen, Frau Blum. Bitte.", "Leave it where it is, Mrs Blum. Please.",
    "quiet, pleading, sincere", 1.2)
say("b32", "broemmel", "Einer muss anfangen.", "Someone has to begin.", "quiet, to himself, resolved", 1.0)

# 9. At the front door. Snow. Three men with hoods.
scene("door")
beat("bulb", 4.4)
beat("car", 4.8)
say("b33", "broemmel", "So. Jetzt sieht man sich.", "There. Now we can see each other.",
    "trying to sound calm, a little shaky", 0.9)
say("a1", "adler", "Bist du der Brömmel? Ich bin Adlerblick. Das ist Wahrheitsritter.",
    "Are you Brömmel? I'm EagleEye. That's KnightOfTruth.", "rough, trying to sound tough", 0.3)
say("f1", "fahrer", "Und ich bin nur der Fahrer.", "And I'm just the driver.", "shy, apologetic", 0.7)
say("a2", "adler", "Also, wo ist sie, die Verschwörung?", "So where is it, the conspiracy?", "rough, impatient", 0.6)
say("b34", "broemmel", "Die habt ihr gefunden. Ich bin der Chef.", "You've found it. I'm the boss.",
    "gathers all his courage, dry", 0.8)
say("a3", "adler", "Was?", "What?", "confused, annoyed", 0.5)
say("b35", "broemmel", "Wir haben alle Bänke. Die roten Schilder zeigen, wo es langgeht. Und jeder kriegt Chips.",
    "We've got all the benches. The red signs show the way. And everybody gets chips.",
    "dry, serious, like a gangster boss", 0.5)
say("f2", "fahrer", "Paprika?", "Paprika?", "hopeful, shy", 0.7)
say("a4", "adler", "Willst du uns auf den Arm nehmen? Du hast uns doch geschrieben!",
    "Are you pulling our leg? You're the one who wrote to us!", "angry, loud", 0.7)
say("b36", "broemmel", "Ja. Drei Jahre lang habe ich geschrieben, was die da drin Schlimmes planen. "
    "Und wisst ihr, was sie geplant haben?",
    "Yes. For three years I wrote about the terrible things they were planning. And do you know what they were planning?",
    "honest, ashamed, getting stronger", 0.9)
say("b37", "broemmel", "Meinen Geburtstag.", "My birthday.", "quiet, moved, voice almost breaking", 1.2)
say("a5", "adler", "Geh zur Seite, Opa.", "Step aside, grandpa.", "threatening, low", 0.9)
say("b38", "broemmel", "Nein.", "No.", "afraid, but firm", 1.1)
say("b39", "broemmel", "Hier wohnt Ruth Blum. Hier wohnen Tom und Emil und Mia. Und hier wohne ich.",
    "Ruth Blum lives here. Tom and Emil and Mia live here. And I live here.",
    "trembling at first, then firm and proud", 0.9)
say("b40", "broemmel", "Nur ihr. Ihr wohnt hier nicht.", "But you. You don't live here.", "firm, quiet, final", 1.6)

# 10. The lights. Color comes back, window by window.
scene("lights")
beat("windows", 17.5)
say("w1", "ritter", "Das sind ja alle.", "That's everybody.", "impressed, intimidated, quiet", 1.2)
say("a6", "adler", "Komm. Wir gehen.", "Come on. We're leaving.", "sullen, defeated, quiet", 0.6)
beat("leave", 3.0)
say("f3", "fahrer", "Gibt es wirklich Kuchen?", "Is there really cake?", "shy, hopeful", 0.6)
say("r19", "ruth", "Kapuze runter. Entschuldigen. Reden. Dann Kuchen. In der Reihenfolge!",
    "Hood down. Apologise. Talk. Then cake. In that order!", "calls down from a window, strict, but not unkind", 0.9)
say("f4", "fahrer", "Entschuldigung.", "Sorry.", "embarrassed, mumbling, sincere", 1.0)

# 11. Surprise.
scene("surprise")
say("b41", "broemmel", "Frau Blum. Es tut mir leid. Jedes Wort.", "Mrs Blum. I'm sorry. For every word.",
    "sincere, ashamed, quiet", 0.8)
say("r20", "ruth", "Darüber reden wir noch. Über jedes Wort. Und morgen erzählen Sie das der Polizei.",
    "We'll talk about that. About every word. And tomorrow you'll tell the police.", "serious, fair", 0.5)
say("b42", "broemmel", "Ja.", "Yes.", "quiet, sincere", 0.6)
say("r21", "ruth", "Gut. Und jetzt gehen Sie raus und kommen noch mal rein.",
    "Good. And now go out and come in again.", "dry, warm", 0.4)
say("b43", "broemmel", "Wieso?", "Why?", "confused", 0.4)
say("r22", "ruth", "Das Kind hat geübt.", "The child has been practising.", "dry, as if it were obvious", 0.8)
beat("again", 4.2)
say("all1", "all", "Überraschung!", "Surprise!", "shouting for joy", 0.4)
beat("color", 2.2)
say("m6", "mia", "Alles Gute, Herr Brummel!", "Happy birthday, Mr Brummel!", "overjoyed", 0.5)

# 12. The party.
scene("party")
beat("dance", 7.0)
say("m7", "mia", "Ich bin eine Echse!", "I'm a lizard!", "proud, cheeky", 0.3)
say("b44", "broemmel", "Ich weiß. Ich habe dich gemeldet.", "I know. I reported you.", "dry, a little embarrassed", 1.5)
say("b45", "broemmel", "Und ihr wolltet mich gar nicht umdrehen?", "And you never meant to turn me?",
    "cautious, slightly embarrassed", 0.4)
say("t5", "tom", "Sie? Viel zu viel Arbeit.", "You? Far too much work.", "amused, dry", 0.9)
say("b46", "broemmel", "Und wer von euch beiden ist ...", "And which one of you two is ...", "curious, clumsy", 0.1,
    read="Und wer von euch beiden ist ...")
say("r23", "ruth", "Herr Brömmel!", "Mr Brömmel!", "warning, strict", 0.3)
say("b47", "broemmel", "... mit dem Abwasch dran?", "... doing the dishes?", "quickly changing his mind, innocent", 0.3,
    read="Mit dem Abwasch dran?")
say("te", "tom", "Er!", "He is!", "instantly, laughing", 0.9)
say("m8", "mia", "Jetzt musst du dir was wünschen!", "Now you have to make a wish!", "excited", 0.3)
beat("blow", 2.4)
say("m9", "mia", "Was hast du dir gewünscht?", "What did you wish for?", "curious, quiet", 0.9)
say("b48", "broemmel", "Eine Glühbirne.", "A light bulb.", "quiet, smiling, moved", 1.2)

# 13. The eighth light.
scene("eighth")
say("b49", "broemmel", "Habe die Verschwörung aufgedeckt. Sie ist echt. Sie haben Kuchen.",
    "Have uncovered the conspiracy. It's real. They have cake.",
    "reads aloud while typing with two fingers, slowly, content", 0.7)
say("b50", "broemmel", "Ich bin jetzt Mitglied. Absenden.", "I'm a member now. Send.",
    "reads aloud while typing, proud, amused", 0.9)
beat("plug", 3.2)
say("n14", "off", "Mein Name ist Brömmel. Herbert Brömmel. Ich wohne in Haus Nummer acht.",
    "The name is Brömmel. Herbert Brömmel. I live at number eight.", "warm, calm, at peace", 0.9)
beat("lamp", 2.6)
say("n15", "off", "Und das darf man ruhig sehen.", "And anyone may see that.", "warm, smiling", 1.0)
beat("house", 9.0)

# 14. What really happened.
scene("cards")
beat("an", 5.0)
beat("billings", 9.5)
beat("neighbours", 7.5)
beat("begin", 6.5)
beat("credits", 11.0)

# The eight notes of the tune, in beats: a word for each of them. Under the
# title the seventh switches the letters off; at the end it crosses out the
# last word, and the eighth puts another one there.
BEAT = 0.60
WORDS = [("Um", 0.0), ("acht", 1.0), ("gehen", 1.66), ("die", 2.0), ("Lichter", 3.0), ("aus", 3.66)]
SEVENTH, EIGHTH = 4.0, 5.0

# (seconds after the beginning of the beat, German, English)
CARDS = {
    "billings": [(0.3, "Billings, Montana. Dezember 1993.", "Billings, Montana. December 1993."),
                 (2.5, "Ein Stein fliegt in ein Kinderzimmer.", "A stone flies into a child's bedroom."),
                 (5.0, "Im Fenster ist ein Chanukka-Leuchter zu sehen.", "In the window you can see a Hanukkah menorah.")],
    "neighbours": [(0.2, "Die Zeitung druckt einen Leuchter zum Ausschneiden.", "The local paper prints a menorah to cut out."),
                   (2.9, "Tausende Nachbarn hängen ihn in ihr Fenster.", "Thousands of neighbours put it in their windows.")],
    "begin": [(0.9, "Einer muss anfangen.", "Someone has to begin.")],
    "credits": [(0.2, "Widersprechen.", "Speak up."), (1.2, "Hinsehen.", "Look closely."), (2.2, "Licht machen.", "Turn on a light.")],
}
HELP = [("Beratung nach queerfeindlicher, antisemitischer", "und rassistischer Gewalt", "verband-brg.de"),
        ("Antisemitismus melden", "", "report-antisemitism.de"),
        ("Opfer-Telefon des Weißen Rings", "", "116 006"),
        ("In Gefahr", "", "110")]
LAST = "Figuren und Handlung sind erfunden. Billings nicht."


def lines():
    return [x for _, items in SCENES for x in items if "who" in x]


if __name__ == "__main__":
    words = sum(len(x["text"].split()) for x in lines())
    rest = sum(x.get("seconds", 0) + x.get("gap", 0) for _, items in SCENES for x in items)
    print(len(lines()), "lines,", words, "words,", f"{rest:.0f} s of pauses and beats")
