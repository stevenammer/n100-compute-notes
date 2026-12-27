"""Rebuild the private reference set from a fixed seed."""
import json
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 849213
rng = random.Random(SEED)
chores = []
truth = []
names = "Vela Orin Kavi Zuno Pella Miru Bexi Luma Tavi Zella".split()
products = "Koru Wisp Nemi Rillo Daxa Vuno Jori Leto Zima Nalo".split()


def token():
    return f"{rng.getrandbits(48):012x}"


def add(instruction, kind, rows, labels=None):
    chore = dict(id=token(), instruction=instruction, answer_kind=kind, items=[])
    if labels:
        chore["labels"] = labels
    for i, (body, answer) in enumerate(rows):
        assert 30 <= len(body) <= 900, body
        assert not labels or answer in labels
        item = dict(id=token(), text=body)
        chore["items"].append(item)
        part = "seen" if i < 20 else "same" if i < 60 else "changed"
        truth.append(dict(chore=chore["id"], item=item["id"], answer=answer, part=part))
    assert len(chore["items"]) == 80
    chores.append(chore)


def day():
    return date(2027, 1, 1) + timedelta(days=rng.randrange(1461))


def amount():
    return f"{rng.randrange(1, 9900000)/100:,.2f}"


def examples(index):
    for block in range(4):
        layouts = list(range(4)) * 5
        rng.shuffle(layouts)
        empty = set(rng.sample(range(20), 3))
        for i, layout in enumerate(layouts):
            changed = block == 3
            missing = i in empty
            name = rng.choice(names)
            ref = f"{rng.choice(products)}-{rng.randrange(100,999)}"
            when = day()
            cash = amount()
            count = rng.randrange(10, 98000)
            other = rng.randrange(1000, 99000)
            if index == 0:
                value = "pending" if missing else "$" + cash
                body = f"{name} Market #{other}\nTotal: {value}\nThanks for shopping"
                if changed:
                    value = "pending" if missing else "USD " + cash
                    body = f"{name} | Estimate ${amount()}\nFinal purchase amount = {value}\nCash tendered: pending"
                answer = cash.replace(",", "")
            elif index == 1:
                value = "TBD" if missing else when.strftime("%m/%d/%Y")
                body = f"Service ticket {ref}\nAppointment: {value}"
                if changed:
                    value = "TBD" if missing else when.strftime("%d %B %Y")
                    body = f"Booked on {day().replace(year=2026,day=1)}. Visit set for {value}."
                answer = when.isoformat()
            elif index == 2:
                body = f"Packing slip {other}\nProduct code: {'unassigned' if missing else ref}"
                if changed:
                    body = f"Order code {other} / SKU [{'unassigned' if missing else ref}] / dock {name}"
                answer = ref
            elif index == 3:
                value = "unknown" if missing else str(count)
                body = f"Warehouse {name} | Batch {other}\nBoxes shipped: {value}"
                if changed:
                    value = "unknown" if missing else f"{count:,}"
                    body = f"Loaded {other:,} cartons. Dispatched: {value} cartons."
                answer = str(count)
            elif index == 4:
                value = "pending" if missing else "$" + cash
                body = [
                    f"Invoice {ref}\nSubtotal ${amount()}\nBalance due: {value}",
                    f"{name} statement | Paid ${amount()} | Still owed {value}",
                    f"Due now = {value}\nNext bill estimate ${amount()}\nRef {ref}",
                    f"{ref}: Previous balance ${amount()}. Please pay {value}.",
                ][layout]
                if changed:
                    value = "TBD" if missing else cash + " USD"
                    body = f"Account {ref}\nAmount due next month: ${amount()}\nOutstanding today [{value}]\nOriginal charge ${amount()}"
                answer = cash.replace(",", "")
            elif index == 5:
                value = "TBD" if missing else when.strftime(["%m/%d/%Y", "%b %d, %Y", "%Y-%m-%d", "%B %d %Y"][layout])
                body = [
                    f"{ref} | Requested {day().replace(day=1,year=2026)} | Confirmed delivery {value}",
                    f"Delivery booked for {value}\nOrder {ref} placed 2026-10-04",
                    f"{name} / dispatch 2026-12-01 / arrival confirmed: {value}",
                    f"Quote dated 2026-08-10. {ref} will arrive on {value}.",
                ][layout]
                if changed:
                    value = "awaiting approval" if missing else when.strftime("%d.%m.%Y")
                    body = f"{ref} | Tentative arrival 03.04.2027\nGuaranteed drop-off (DD.MM.YYYY): {value}"
                answer = when.isoformat()
            elif index == 6:
                value = "unassigned" if missing else ref
                old = f"{name}-{other}"
                body = [
                    f"Job {other}\nOld tag {old}\nCurrent asset tag: {value}",
                    f"Inventory | asset ID {value} | location {old}",
                    f"Serial {old}. Unit now tagged {value}.",
                    f"Active tag [{value}]\nReturn label [{old}]",
                ][layout]
                if changed:
                    body = f"Active tag (retired yesterday): {old}\nReplacement identifier in use today = <{value}>"
                answer = ref
            else:
                value = "unknown" if missing else f"{count:,}"
                body = [
                    f"{ref}\nOrdered {other:,} units\nAccepted {value} units",
                    f"{name} | Passed inspection: {value} pcs | Held: {other:,} pcs",
                    f"Rejected: {other:,}\nReleased into stock: {value}\nLot {ref}",
                    f"Lot {ref}: {value} pieces approved, {other:,} pieces awaiting review.",
                ][layout]
                if changed:
                    size = rng.choice([6, 12, 24])
                    body = f"{ref}: Passed inspection: {'unknown' if missing else f'{count:,}'} cases ({size} pieces each). Held: {other:,} pieces."
                    count *= size
                answer = str(count)
            if index >= 4 and rng.choice([True, False]):
                body += f"\nDesk {rng.randrange(10,99)} / logged by {rng.choice(names)}"
            yield body, "MISSING" if missing else answer


def extraction():
    tasks = [
        ("Return the final purchase total in dollars, with exactly 2 decimals and no currency sign or commas. Ignore estimates and tender.", "number"),
        ("Return the scheduled service visit date as YYYY-MM-DD. Slash dates use month/day/year. Ignore the booking date.", "date"),
        ("Return just the product code (SKU), including its hyphen. Ignore order and slip numbers.", "text"),
        ("Return the number of boxes (cartons) shipped as an integer without commas. Count only dispatched boxes.", "number"),
        ("Return the amount still owed for payment now in dollars with exactly 2 decimals, without commas or currency signs. Ignore past balances and future bills.", "number"),
        ("Return the confirmed delivery date as YYYY-MM-DD. Slash dates use month/day/year. Ignore tentative dates.", "date"),
        ("Return just the asset tag currently in use, including the hyphen. Ignore retired tags and serial numbers.", "text"),
        ("Return the number of individual pieces accepted into stock (passed inspection) as an integer without commas. Multiply accepted cases by pieces per case. Exclude held and rejected goods.", "number"),
    ]
    for index, (instruction, kind) in enumerate(tasks):
        add(instruction + " Return MISSING if the requested value is unavailable.", kind, examples(index))

# Each line contains context, a positive reply and a negative reply.
promises = """Send me a copy tonight?|It'll be in your inbox before dinner tonight.|Tonight's when I find out if I can send it.
Will you cover my shift?|Go ahead and take the day off. I'll work it.|Go ahead and ask the lead if I can work it.
Can you book the hall?|Leave the reservation to me.|Leave me the number for reservations.
Will you pick up the prints?|I'm on my way to collect them for you now.|I'm on my way past the print shop now.
Can you deliver by Friday?|Friday at the latest, you have my word.|Friday at the latest is what I'm hoping for.
Will you call the buyer?|I hate phone calls but I'll make this one.|I'd make this one if I had the number.
Can you fix the latch?|Once I finish lunch I'll fix it.|Once I finish lunch I'll see if it's fixable.
Will you pay for shipping?|Put the freight on my tab.|Put the freight on the quote for me to review.
Can you write the minutes?|Consider me your scribe for the meeting.|Consider me if your scribe drops out.
Will you send the proof?|You'll have it from me tomorrow.|You'll hear tomorrow whether it's ready to send.
Could you bring chairs?|How many should I bring? Count on me for six.|How many would I need to bring if I agree?
Can you post the notice?|I haven't yet but I will today.|I haven't yet and I might today.
Will you take the late route?|That's the one I'll drive.|That's the one I'd prefer.
Can you handle the cleanup?|You can cross that off your list. It's mine.|You can put me down as a backup possibility.
Will you renew the permit?|I'll file the renewal even if the fee goes up.|I'll file the renewal only if the fee stays flat.
Can you check the receipts?|I'll go through every one before I leave.|I could go through them if my shift ends early.
Will you feed the cats?|I'll feed both before work.|I'll find out who feeds them before work.
Can you order lunch?|I'm putting in the order for us now.|I'm looking at the menu now.
Will you host the workshop?|Tell everyone I'm their host.|Tell everyone I'm considering it.
Could you close the account?|I'll close it after this call.|I'll check the rules after this call.
Will you return the keys?|I'm dropping them off on my way home.|I'm hoping to be near the office on my way home.
Can you print the flyers?|I'll run them off myself.|I'll ask what a print run costs.
Will you teach the class?|I've blocked my morning to teach it and I'll be there.|I've blocked my morning in case I decide to teach.
Can you walk the client through setup?|Send them my way. I'll guide them.|Send me their details and I'll check my schedule.
Will you patch the roof?|I'll seal that leak before dark.|I'll price the materials before dark.
Could you drive me home?|Be at the curb at six. I'm your ride.|Be at the curb at six if I manage to borrow a car.
Will you update the roster?|I'm adding the new names right now.|I'm gathering the new names for whoever does it.
Can you wash the uniforms?|I'll wash them even if I have to stay late.|I'd wash them but I'm going home early.
Will you check the locks?|That's my round tonight. I'll check every door.|That used to be my round.
Can you send a reminder?|I'll remind the whole team at lunch.|I'll think about reminding them at lunch."""
promises_new = """Need someone to lock up.|Last one out? That's me. I'll turn the key.|Last one out turns the key. Who's staying?
I need a refund issued.|I've scheduled the refund myself. It goes out at noon.|I've scheduled a review of your refund request.
The invoice needs correcting.|My error. A corrected copy is coming from me.|My error. Can someone send a corrected copy?
Who's taking the dog out?|Hand me the leash. We're going for a walk.|Hand me the leash. I'll find a walker.
We still need a driver.|Save me the driver's seat. I'm taking us there.|Save me a seat if someone can take us there.
Any volunteers to pack?|Packing's on me this time too.|Packing fell to me last time too.
The plants need water.|No need to ask twice. I'll get the hose and water them.|No need to ask me. The forecast says rain.
Someone needs to greet guests.|I'll be at the door to welcome everyone.|I'll be at the door waiting for the greeter.
Who can translate this?|My afternoon's booked but I'll translate it tonight.|My afternoon's booked but tonight might work.
The samples need labels.|I said I'd label them and I stand by that.|I said I'd ask about labels and I did."""

fits = """I can only meet after school lets out at three this afternoon.|How about half past three?|How about half past two this afternoon?
I leave at noon and need a full hour this morning.|Let's start a quarter to eleven.|Let's start a quarter past eleven.
I'm free weekdays except the day before Friday.|Let's meet the day after Tuesday.|Let's meet the day after Wednesday.
I need a day off between delivery on Monday and setup.|Setup on Wednesday then.|Setup on Tuesday then.
I can come before lunch at one or after four.|Let's try twelve thirty in the afternoon.|Let's try one thirty in the afternoon.
I need to be home by five this afternoon. The ride takes forty minutes.|I'll drop you at the bus at four ten for immediate departure.|I'll drop you at the bus at four thirty for immediate departure.
I work Monday through Thursday and can't meet on workdays.|Let's catch up Friday.|Let's catch up Thursday.
I'm away the first two weeks of May, back on the fifteenth.|May sixteen works here.|May twelve works here.
I need two hours before closing at six.|Start at four sharp.|Start at four fifteen.
I can meet any morning except Monday.|Tuesday just before noon?|Tuesday just after noon?
I need it before the weekend starts Saturday.|I'll bring it Friday evening.|I'll bring it Saturday morning.
My break runs from noon to one. I need twenty minutes.|Let's meet at half past noon.|Let's meet at ten to one.
I can't start until the shop opens at nine today.|Quarter past nine then.|Quarter to nine then.
I can join any time outside my two to four shift.|Let's talk at half past four.|Let's talk at half past two this afternoon.
I need it at least a week before the show on June ten.|I'll deliver June second.|I'll deliver June fourth.
I'm free between breakfast at eight and lunch at noon.|Ten in the morning works here.|Two in the afternoon works here.
I need delivery after the shop closes at five.|I can come at six tonight.|I can come at four today.
I need it no later than the third day of March.|March third it is.|March fourth it is.
I can only meet in town. I'm away Saturday and Sunday only.|I'll meet you in person on Monday when you're back in town.|I'll meet you in person this Sunday.
I can meet on the last day of April only.|April thirty then.|April twenty nine then.
Only the day before my Wednesday trip works.|Tuesday then.|Thursday then.
I'm available for up to an hour starting at noon.|Lunch at noon for fifty minutes.|Lunch at noon for seventy minutes.
I can stay until eight tonight and the class takes three hours.|Let's begin at five this afternoon.|Let's begin at six this evening.
I need to leave at least thirty minutes before the train at noon.|We'll finish by eleven this morning.|We'll finish at eleven forty this morning.
The printer is down until Friday morning. We need it running for our meeting.|Meet Friday afternoon.|Meet Thursday afternoon.
I only take calls between ten and noon.|Call at eleven in the morning.|Call at one in the afternoon.
I have to be gone before the noon bell.|You can leave at eleven fifty.|You can leave at noon.
I need a weekend appointment.|Sunday afternoon is open.|Friday afternoon is open.
Any day after the fifteenth this month works.|Let's book the sixteenth.|Let's book the fifteenth.
I need at least forty minutes after my shift ends at three.|Four in the afternoon then.|Half past three then."""
fits_new = """The hall is ours from dusk to midnight. Dusk begins at seven in the evening.|Start at nine tonight.|Start at six tonight.
I'm free on alternate days starting Monday.|How about this coming Wednesday in that same week?|How about Tuesday in that same week?
Our clock runs two hours ahead of yours. I need it by noon here.|I'll send at nine my time this morning.|I'll send at eleven my time this morning.
I can't open until both keys arrive at eight and ten this morning.|Open at eleven today.|Open at nine today.
I need three consecutive days ending by Friday.|Wednesday through Friday inclusive.|Thursday through Saturday inclusive.
I need a slot entirely within daylight, sunrise at six in the morning and sunset at eight tonight.|Seven this morning for an hour.|Seven thirty tonight for an hour.
We need a half hour to reset after the film ends at noon.|Doors at twelve forty.|Doors at twelve twenty.
I have the van this morning until noon and the round trip takes two hours.|Leave at half past nine this morning.|Leave at half past ten this morning.
Only the middle day of the three day fair works. It opens Friday.|Saturday it is.|Sunday it is.
The cake needs overnight cooling after baking Monday afternoon.|I'll ice it Tuesday morning.|I'll ice it Monday evening."""

feedback = """I ordered a quiet room.|I learned every word of the party downstairs. So much for sleep.|I slept through the party downstairs. Just what I needed.
The box arrived open.|I'm disappointed you sent it out like that.|Thanks for leaving it open as requested.
I waited ten minutes.|I paid for instant service. What a waste.|I expected an hour. You made my day.
I got a second invoice.|One bill for one job would have been plenty.|Thanks for sending the spare copy I asked for.
About today's soup.|Was the salt shaker lid loose? I couldn't finish it.|I usually add salt but this was perfect.
The driver took the long route.|I really didn't appreciate paying for the scenery.|I loved seeing the river at no extra cost.
The jacket runs small.|So much for the size guide. I can't zip it.|The size guide saved me. The larger one fits.
You moved my table outside.|In the rain. Seriously?|Best view in town. Thanks!
Your reminder woke me.|Could you pick a worse time? It's still dark.|Just in time for the flight. Thank you.
The repair lasted a week.|Now I'm right back where I started. Money down the drain.|That's all I needed before retirement. Worth every penny.
About the new wrapping.|It took scissors and half my lunch break. Ridiculous.|It survived three flights. I'm impressed.
My order came early.|I paid extra to avoid that. Now the ice has melted.|I was worried about the ice but it's still frozen. Thanks.
The new menu is short.|I miss having an actual choice around here.|Finally I can decide in under an hour!
I tried the express line.|Funny name for the slowest line in town.|It really lives up to the name. Thanks.
You called three times.|Once was plenty. Please give me some space.|Thanks for sticking with it until I picked up.
I bought the last loaf.|Stale enough to prop a door open. What a letdown.|Still warm on the walk home. Lucky me.
The courier rang the bell.|Right under the sign asking for silence. Thanks for waking the baby.|Thanks for making sure I heard it over the vacuum.
I visited your new location.|I liked the old one where I could actually park. This was a mess.|I liked the old one and this is even easier to reach.
My parcel is here.|The label says fragile. The pieces agree. I'm furious.|The label says fragile and you treated it that way. Thanks.
I tried to cancel.|Being sent in circles for an hour was infuriating.|I expected a fight and got a refund in seconds. Thanks.
My flowers came today.|They looked ready for the compost heap. How embarrassing.|They look ready for a magazine cover. Gorgeous.
I joined the online lesson.|I paid to learn and spent it staring at a frozen screen. Disappointing.|I learned more than I expected. Thank you.
The shop was packed.|Only one cashier? That was painful.|The team kept things moving beautifully.
I asked for plain coffee.|Is there any coffee under this mountain of cream? I'm annoyed.|Thanks for checking before adding cream. It's perfect black.
I used the pickup desk.|I might as well have stayed in line. Terrible wait.|I skipped the whole line. What a relief.
The tailor shortened the pants.|Now my ankles are on display. I hate the result.|No more dragging hems. Perfect.
I'm writing about the cake.|Beautiful outside but raw inside. I want a refund.|Beautiful outside and even better inside. Thanks!
I rented a bike.|Pushing it back uphill with a broken chain wasn't my idea of fun.|I thought I'd be pushing uphill but the gears made it easy. Loved it.
I ordered a large.|I'd hate to see what you call small. What a ripoff.|I had to share to finish it. Excellent value.
I booked a wake-up call.|Good thing I set my own alarm. Yours never came. Unacceptable.|Good thing you called. My alarm failed. Thanks."""
feedback_new = """My review of the sunrise tour.|Five stars for the sunrise. Zero for leaving us behind.|Zero sleep last night. Five stars for getting us there on time.
I said no onions.|Apparently that translated to extra onions. Lunch ruined.|You even checked the sauce. I appreciate the care.
I used your waterproof cover.|My wet laptop would like a word with your designer.|The storm tried its best and lost. Everything stayed dry.
A note about the silent retreat.|Your leaf blower gave quite the keynote. Never again.|Even the grounds crew kept it quiet. I'll be back.
You promised a window seat.|Lovely view of a blank wall. Can I get my money back?|I could count the boats from my seat. Loved it.
I booked the beginner class.|By beginner did you mean Olympic finalist? I was lost.|I came in lost and left able to teach it. Brilliant.
On your gift service.|Nothing says surprise like printing the contents on the front. Thanks for spoiling it.|Nothing gave it away until she opened it. Thanks!
My take on the new mugs.|The handles are decorative at best. My fingers won't fit.|Even my big hands fit the handles. Nicely done.
My first visit to the spa.|I came to unwind and left needing another vacation. Awful service.|I forgot what stress felt like. Wonderful service.
A word on your rush fee.|I could have walked there faster. I want that fee back.|I barely had time to blink. Worth every penny."""

substitutes = """I need a snack free of nuts.|Rice cakes made only from rice and salt in a nut-free kitchen.|Rice cakes topped with crushed almonds.
I need a chair weighing no more than ten kilos.|A folding seat weighing eight kilos.|A solid oak seat weighing twelve kilos.
I need a private room for four.|A closed office with four seats for your group alone.|Four seats at a shared table in the lobby.
I need a bag that leaves both hands free.|A backpack with two shoulder straps.|A tote with only a short hand grip.
I need something to write with that I can erase.|A pencil with a rubber on the end.|A permanent ink pen.
I need a drink without caffeine.|Plain sparkling water.|Double espresso over ice.
I need shoes with closed toes.|Lace-up boots covering the whole foot.|Sandals with the front cut away.
I need to listen without disturbing anyone nearby.|Headphones with no sound leakage.|A loudspeaker that fills the room.
I need to see the contents without opening the box.|A clear glass case with no lining.|A sealed opaque tin without windows.
I need a table that seats at least six.|A round table with space for eight.|A booth with space for five at most.
I need a coat that keeps rain out.|A waterproof shell with sealed seams.|A cotton jacket that soaks through in showers.
I need a light that works during a power outage.|A charged battery lantern.|A lamp powered only by a wall socket.
I need to carry soup upside down without spilling it on the bus.|A leakproof flask with a screw cap.|An open bowl with no lid.
I need a sign people can read from either side.|A board printed front and back with the same message.|A board printed on the front and blank on the back.
I need a dessert with no dairy.|Frozen fruit made solely from berries.|Frozen berries folded into cow's milk yogurt.
I need wrapping I can reuse.|A cloth square that unties intact.|A wrapper that disintegrates when opened.
I need a way to wake up without sound.|A vibrating wrist alarm with silent mode.|A bell that only rings aloud.
I need a vegan sandwich.|Bread made solely of flour and water filled with tomatoes.|Bread filled with roast chicken.
I need to keep a gate shut while letting air through.|A sturdy mesh gate with a latch.|An airtight solid panel covering the opening.
I need to take a picture underwater.|A camera rated for full submersion.|A camera that fails if submerged.
I need a gift that fits in a pocket.|A coin the size of a button.|A full size refrigerator.
I need to serve tea hot without reheating it for an hour.|A flask that keeps tea hot for six hours.|A cup that chills tea to room temperature in minutes.
I need a place to sleep away from street noise.|A soundproof bedroom.|A cot beside loud traffic with no sound barrier.
I need to fasten pages without piercing them.|A smooth paper clip.|A stapler that punches through each sheet.
I need to carry a passenger on my bicycle legally under our rule requiring a dedicated seat.|A tandem bicycle built with two seats.|A single seat bicycle with a luggage rack only.
I need a container that holds a full liter.|A jug with room for fifteen hundred milliliters.|A jar holding at most five hundred milliliters.
I need to cut paper in a straight line.|A working paper trimmer with a straight guide.|A dull spoon with rounded edges that cannot cut.
I need to keep the floor dry under wet boots.|A watertight tray with raised edges.|A rack that lets water drip onto the floor.
I need live plants for a display.|Growing herbs in pots.|Silk replicas of herbs.
I need a lock I can open without carrying a key.|A combination lock that opens with a memorized code.|A lock requiring a physical key every time."""
substitutes_new = """The doorway is eighty centimeters wide. The rigid crate must fit through.|A cube with sides of seven tenths of a meter.|A cube with sides of nine tenths of a meter.
We need a dozen matching plates.|Two identical sets of six white plates.|Six red plates and six blue with no matching colors between sets.
I need to charge two phones at once.|A twin charger with independent outputs for both phones.|A charger with two plugs but only one can run at a time.
I need to take notes where electronics are banned.|A paper pad and a piece of charcoal.|A tablet in airplane mode.
I need to give everyone the same amount of cake with none left over. There are three guests and slices must stay whole.|Half a dozen equal slices.|Eight equal slices.
The package must stay upright even when the outer box flips.|A weighted swivel keeps the inner package vertical through any rotation.|Straps hold the package fixed to the outer box.
I need a mirror I can use without holding it or mounting it to a wall.|A tabletop mirror with a built-in stand.|A handheld mirror that lies face down unless held or wall mounted.
We need seats for two adults and twins, one seat each.|A bench for four.|A three-seat couch.
I need to mail the gift flat without folding it.|A print already flat inside a rigid envelope.|A rigid glass sphere in a padded bag.
I need the design to disappear after the first wash.|A dye that dissolves completely in the first wash.|An ink that sets permanently on contact with water."""


def judgment(instruction, labels, regular, novel):
    def rows():
        for block in range(4):
            pool = (novel if block == 3 else regular).splitlines()
            if block != 3:
                pool = pool[block * 10:block * 10 + 10]
            batch = []
            formats = [0, 1, 2] * 6 + [0, 1]
            rng.shuffle(formats)
            for j, line in enumerate(pool):
                context, *responses = line.split("|")
                options = list(zip(responses, labels[:2], strict=True))
                if len(labels) == 3:
                    if j == 8:
                        reply = "I'll send the time later." if regular == fits else "The catalog entry is blank."
                        options[0] = (reply, labels[2])
                    if j == 3:
                        reply = "No time given." if regular == fits else "No description provided."
                        options[1] = (reply, labels[2])
                for response, label in options:
                    sender, recipient = rng.sample(names, 2)
                    layout = formats.pop()
                    body = [
                        f"{sender}: {context}\n{recipient}: {response}",
                        f"From {sender} to {recipient}: {context}\nReply: {response}",
                        f"Thread #{rng.randrange(100,999)}\n{context}\n> {response}",
                    ][layout]
                    if block == 3:
                        body = f'Call notes / {sender} said "{context}" and {recipient} responded "{response}"'
                    if regular == feedback:
                        body = (f"Customer voicemail transcript ({sender}) / {context} {response}" if block == 3
                                else [f"{sender} writes: {context} {response}", f"Review #{rng.randrange(100,999)}\n{context}\n{response}", f"From {sender} to {recipient}\n{context} {response}"][layout])
                    batch.append((body, label))
            rng.shuffle(batch)
            yield from batch
    add(instruction, "label", rows(), labels)


def main():
    extraction()
    judgment("Treat the opening as a request for the job mentioned. Does the reply commit the replier personally to doing the requested job? Return committed for a definite undertaking, including work already set in motion. Return unclear for an unmet condition, a possibility, a promise only to investigate, or missing evidence.", ["committed", "unclear"], promises, promises_new)
    judgment("Does the proposed time satisfy all the first speaker's scheduling requirements? Return fits if so, otherwise conflict. Allow exact deadlines. Assume the same local calendar and clock unless stated, immediate transmission, the daytime reading for unspecified hours (eight through eleven in the morning, twelve through seven in the afternoon or evening), and zero duration unless specified. Return unknown if a time or requirement is missing.", ["fits", "conflict", "unknown"], fits, fits_new)
    judgment("Read the whole customer message. Return complaint if the writer expresses dissatisfaction with any part of the product or service, including sarcasm. Return other for praise, neutral reports, or missing feedback.", ["complaint", "other"], feedback, feedback_new)
    judgment("Does the offered alternative meet the first speaker's stated practical requirement? Use ordinary meanings and only the constraints given. Return works if it meets them all, fails if it violates any, or unknown if information is missing.", ["works", "fails", "unknown"], substitutes, substitutes_new)
    for path, data in [('chores.jsonl', chores), ('truth.jsonl', truth)]:
        with Path(path).open('w', encoding='utf8') as out:
            for row in data:
                print(json.dumps(row, ensure_ascii=False), file=out)


if __name__ == "__main__":
    main()
