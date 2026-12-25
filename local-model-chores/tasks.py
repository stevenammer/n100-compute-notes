"""40 tasks in five families that mirror the owner's local-model chores. All made up. Graders are mechanical."""
import json, re, subprocess, sys
def j(s):
    m = re.search(r'\{.*\}|\[.*\]', s, re.S)
    try: return json.loads(m.group(0)) if m else None
    except ValueError: return None
T = []
def add(fam, prompt, grade, n=200): T.append(dict(fam=fam, id=f'{fam}-{sum(t["fam"]==fam for t in T)}', prompt=prompt, grade=grade, n=n))

L = 'interview, rejection, confirmation, offer, other'
for text, want in [
 ("Thanks for applying to Northwind. We've received your application and will review it.", 'confirmation'),
 ("We'd like to set up a 30 minute call with the hiring manager. What times work Tuesday?", 'interview'),
 ("After careful review we've decided to move forward with other candidates.", 'rejection'),
 ("We're pleased to extend you the position of Operations Lead. The letter is attached.", 'offer'),
 ("Your weekly job alert: 14 new roles match your search.", 'other'),
 ("Thank you for interviewing. Unfortunately the role has been filled internally.", 'rejection'),
 ("Please pick a slot on my calendar for your first-round screen.", 'interview'),
 ("Join our webinar on writing a better resume this Thursday.", 'other')]:
    add('classify', f'Classify this email as exactly one of: {L}.\nEmail: {text}\nAnswer with the one word only.',
        lambda o, w=want: re.findall(r'[a-z]+', o.lower())[:1] == [w], 12)

for who, co, day, amt in [('Dana Reyes','Contoso','March 3',420), ('Lee Park','Fabrikam','June 17',95), ('Sam Ortiz','Initech','August 9',1280), ('Ari Cohen','Globex','May 22',60),
                         ('Jo Nakamura','Umbrella Labs','January 14',310), ('Pat Singh','Stark Foods','October 2',775), ('Kit Morales','Wayne Tools','April 30',150), ('Rae Kim','Hooli','July 5',2040)]:
    add('extract', f'Note: "{who} from {co} called. They want delivery on {day} and the quote was ${amt}."\nReturn only JSON with keys name, company, date, amount (number).',
        lambda o, w=(who, co, day, amt): (d := j(o)) is not None and isinstance(d, dict) and [d.get('name'), d.get('company'), d.get('date'), d.get('amount')] == list(w), 100)

for text in ["We are unable to ship your order until Friday.", "I do not think it is ready, and we cannot launch today.", "You are going to love what we have built.",
             "He is not available, but she will call you back.", "They do not have the file and it is not on the server.", "I am sorry we did not reply sooner.",
             "It is important that you do not share this code.", "We have been waiting and we are still not sure."]:
    words = set(re.findall(r'[a-z]{5,}', text.lower()))
    add('rewrite', f'Rewrite using contractions wherever natural and no dashes. Keep the meaning. Output only the sentence.\n"{text}"',
        lambda o, w=words: bool(re.search(r"\w[’']\w", o)) and not re.search(r'[—–]| - ', o) and len(o) < 200 and len(w & set(re.findall(r'[a-z]{5,}', o.lower()))) >= len(w) * 0.6
                           and not re.search(r'\b(do not|cannot|can not|we are|you are|it is|I am|did not|does not|is not)\b', o, re.I), 80)

def code(o, call, want):
    m = re.search(r'```(?:python)?\s*(.*?)```', o, re.S); src = m.group(1) if m else o
    prog = src + f'\nimport sys\nsys.exit(0 if ({call}) == ({want!r}) else 1)\n'
    box = ['bwrap', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64', '--symlink', 'usr/bin', '/bin', '--tmpfs', '/tmp', '--unshare-all', '--die-with-parent', '--clearenv']
    try: return subprocess.run(box + ['/usr/bin/python3', '-I', '-c', prog], timeout=10, capture_output=True).returncode == 0
    except subprocess.TimeoutExpired: return False
for spec, call, want in [
 ('second_largest(nums) returning the second largest distinct value, or None', '[second_largest([3,1,3,2]), second_largest([5,5])]', [2, None]),
 ('count_vowels(s) counting a,e,i,o,u in any case', "count_vowels('Orlando AI')", 5),
 ('merge_ranges(r) merging overlapping [start,end] pairs, sorted', 'merge_ranges([[5,7],[1,3],[2,4]])', [[1,4],[5,7]]),
 ('is_balanced(s) checking ()[]{} nesting', "[is_balanced('{[()]}'), is_balanced('([)]')]", [True, False]),
 ('dedupe(items) removing duplicates and keeping first-seen order', "dedupe(['b','a','b','c','a'])", ['b','a','c']),
 ('to_minutes(t) turning "H:MM" into total minutes', "to_minutes('12:05')", 725),
 ('top_word(text) returning the most common word, lowercased, punctuation ignored', "top_word('The cat. the dog, THE end')", 'the'),
 ('fizz(n) returning a list for 1..n with "Fizz","Buzz","FizzBuzz" replacing multiples of 3, 5, 15 and ints otherwise', 'fizz(5)', [1,2,'Fizz',4,'Buzz'])]:
    add('code', f'Write a Python function {spec}. Reply with only one python code block.', lambda o, c=call, w=want: code(o, c, w), 260)

for n, status in [(4,'done'), (5,'paid'), (6,'sent'), (4,'closed'), (5,'shipped'), (6,'filed'), (4,'booked'), (5,'approved')]:
    rows = [{"id": 100+i, "city": ["Ocala","Tampa","Miami","Orlando"][(i*3+n)%4], "nights": 2+(i*5)%6, "status": "pending"} for i in range(n)]
    add('edit', f'Return this JSON array unchanged except set every status to "{status}". Output only JSON.\n{json.dumps(rows)}',
        lambda o, w=[dict(r, status=status) for r in rows]: j(o) == w, 400)
