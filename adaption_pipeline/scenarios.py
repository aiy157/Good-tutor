"""Synthetic rules and answer keys. No model outputs or course files are used."""

from dataclasses import dataclass
from random import Random


@dataclass(frozen=True)
class Solution:
    answer: int | str | list[int]
    # Each tuple is the operation taught and its observable application.
    work: tuple[tuple[str, str], ...]


def single(answer, rule, trace):
    return Solution(answer, ((rule, trace),))


@dataclass(frozen=True)
class Problem:
    family: str
    question: str
    valid: Solution
    counterfactual: Solution
    distractor: str


def training(n: int, rng: Random):
    a, b = rng.sample(range(5, 80), 2)
    x, y = rng.sample(range(1, 12), 2)
    # Four units split 1:3 keep the means and their average exact.
    m, k = n + 12, n + 32
    size, other = (x, 3*x) if n % 2 else (3*x, x)
    total = size*m + other*k
    yield Problem(
        "weighted_average",
        f"Class A has {size} students averaging {m}. Class B has {other} averaging {k}. "
        "What is the average score of all students?",
        Solution(total // (size+other), (
            ("Multiply each average by its class size.", f"{m} × {size} = {m*size} and {k} × {other} = {k*other}"),
            ("Add the products and divide by the total number of students.",
             f"({m*size} + {k*other}) ÷ {size+other} = {total//(size+other)}"),
        )),
        Solution((m+k)//2, (
            ("Add both class averages.", f"{m} + {k} = {m+k}"),
            ("Divide the sum by two.", f"{m+k} ÷ 2 = {(m+k)//2}"),
        )),
        "Class scores range from 0 to 100.",
    )

    left = [n - 22, n + x, n + x + y]
    right = [n - y, n + y]
    merged = sorted(left + right)
    # Compute the public trace by taking from the front of the two lists.
    first, second = left.copy(), right.copy()
    selected = []
    while first and second:
        selected.append((first if first[0] <= second[0] else second).pop(0))
    yield Problem(
        "merge_sort", f"Merge {left} and {right} into one ascending list.",
        Solution(merged, (
            ("Compare the first remaining items and take the smaller one each time.", f"Take {selected} in order."),
            ("Append the remaining items when one list is empty.", f"Append {first+second} to get {merged}."),
        )),
        single(left+right, "Put the entire left list before the right list.", f"{left} followed by {right} gives {left+right}."),
        "Both input lists are already sorted.",
    )

    length = n + 14
    yield Problem(
        "rectangle", f"A rectangular field measures {length} m by {x} m. Find its area as a number.",
        single(length*x, "Area is length times width.", f"{length} × {x} = {length*x}"),
        single(length+x, "Area is length plus width.", f"{length} + {x} = {length+x}"),
        "Opposite sides are parallel.",
    )
    duration = 2*n + 3
    yield Problem(
        "minutes", f"Convert a {duration}-minute recording into seconds.",
        single(duration*60, "Multiply minutes by 60 to obtain seconds.", f"{duration} × 60 = {duration*60}"),
        single(duration*100, "Multiply minutes by 100 to obtain seconds.", f"{duration} × 100 = {duration*100}"),
        "Converting hours to minutes uses 60 minutes per hour.",
    )
    tickets = [n+100, n+113, n+118]
    yield Problem(
        "queue", f"Tickets {tickets} arrived in this order at a FIFO queue. Which ticket is called next?",
        single(tickets[0], "Serve the earliest arrival first.", f"First arrival is ticket {tickets[0]}."),
        single(tickets[-1], "Serve the most recent arrival first.", f"Last arrival is ticket {tickets[-1]}."),
        "Each ticket belongs to one person.",
    )
    yield Problem(
        "parity", f"Classify {n+100} as even or odd.",
        single("odd" if n % 2 else "even", "A remainder of zero on division by two means even, otherwise odd.",
               f"{n+100} divided by 2 leaves {n%2}, so it is {'odd' if n%2 else 'even'}."),
        single("even" if n % 2 else "odd", "A remainder of zero on division by two means odd, otherwise even.",
               f"{n+100} divided by 2 leaves {n%2}, so it is {'even' if n%2 else 'odd'}."),
        "The input is a positive integer.",
    )
    count = n + 11
    yield Problem(
        "shelf", f"Shelf {a} contains {count} boxes of {x} beads. Remove {y} loose beads. How many remain?",
        _solution(count, x, y, -1), _solution(count, x, y, 1),
        "The shelf number is printed on each box.",
    )
    yield Problem(
        "progression", f"The first term is {n}. The step is {x}. Find the fourth term of this arithmetic progression.",
        single(n+3*x, "Add the step three times to get from the first to fourth term.", f"{n} + 3 × {x} = {n+3*x}"),
        single(n+4*x, "Add the step four times to get from the first to fourth term.", f"{n} + 4 × {x} = {n+4*x}"),
        "A step can be positive or negative.",
    )
    token = f"R{n+12}"
    yield Problem(
        "transit", f"A parcel on route {token} reaches the station. Which gate should it use?",
        single(f"G{a}", f"Route {token} uses gate G{a}.", f"Look up {token} and choose G{a}."),
        single(f"G{b}", f"Route {token} uses gate G{b}.", f"Look up {token} and choose G{b}."),
        f"Route R{n+13} uses gate G{y}.",
    )
    goods = 100*(n+1)
    yield Problem(
        "discount", f"A product costs {goods} credits and has a {x}% discount. What is the adjusted price?",
        single(goods-(n+1)*x, "Price after discount equals price times (100 minus the rate) divided by 100.",
               f"{goods} × {100-x} ÷ 100 = {goods-(n+1)*x}"),
        single(goods-x, "Subtract the rate as a flat number of credits from the price.", f"{goods} − {x} = {goods-x}"),
        "Every product carries a printed price.",
    )


def _solution(count: int, size: int, change: int, sign: int) -> Solution:
    op, word = ("−", "Subtract") if sign < 0 else ("+", "Add")
    result = count*size + sign*change
    return Solution(result, (
        ("Multiply boxes by beads per box.", f"{count} × {size} = {count*size}"),
        (f"{word} the amount removed when updating the initial count.", f"{count*size} {op} {change} = {result}"),
    ))


def held_out(n: int):
    """Independent domains, question templates and operation rules."""
    values = [n+7, 2*n, n+19, n-9, n+9]
    yield Problem(
        "median", f"Report the median measurement for the sample {values}.",
        single(n+7, "Take the middle entry after sorting by value.", f"Middle of {sorted(values)} is {n+7}."),
        single(n+19, "Take the largest entry after sorting by value.", f"Last of {sorted(values)} is {n+19}."),
        "Negative measurements are possible.",
    )
    people = n + 5
    yield Problem(
        "handshakes", f"At a gathering of {people} people, everyone shakes hands with each other once. How many handshakes?",
        single(people*(people-1)//2, "For N guests count N times (N minus one) divided by two.",
               f"{people} × {people-1} ÷ 2 = {people*(people-1)//2}"),
        single(people*(people-1), "For N guests count N times (N minus one).",
               f"{people} × {people-1} = {people*(people-1)}"),
        "An empty gathering has no handshakes.",
    )
    hour = n + 7
    yield Problem(
        "clock", f"A clock reads {hour}:00. What hour number is shown after 7 hours?",
        single(hour-5, "Add elapsed hours. If the sum exceeds twelve, subtract twelve once.",
               f"{hour} + 7 − 12 = {hour-5}"),
        single(hour-3, "Add elapsed hours. If the sum exceeds ten, subtract ten once.",
               f"{hour} + 7 − 10 = {hour-3}"),
        "Minutes start at zero.",
    )
    yield Problem(
        "temperature", f"Report the Fahrenheit value corresponding to {5*n} degrees Celsius.",
        _degrees(n, 32), _degrees(n, 30),
        "Water boils at 100 degrees Celsius at one atmosphere.",
    )
    fruit = ["plum", "pear", "banana", "peach", "kiwi", "pineapple"][n-1]
    vowels = [c for c in fruit if c in "aeiou"]
    yield Problem(
        "letters", f"Write the vowel count for the fruit name '{fruit}'.",
        single(len(vowels), "Count letters from a, e, i, o and u.", f"The vowels in {fruit} are {vowels}."),
        single(len(fruit), "Count every letter.", f"Count {len(fruit)} letters."),
        "All words use lowercase letters.",
    )
    yield Problem(
        "robot", f"A rover at coordinate {n} travels west for {n+2} ticks. What is its final coordinate?",
        single(n-(n+2)*2, "Moving west decreases the coordinate by 2 per tick.", f"{n} − {n+2} × 2 = {-n-4}"),
        single(n+(n+2)*2, "Moving west increases the coordinate by 2 per tick.", f"{n} + {n+2} × 2 = {3*n+4}"),
        "Moving north has no effect on this coordinate.",
    )
    code = f"V{20+n}"
    state, inverse = ("inactive", "active") if n % 2 else ("active", "inactive")
    target, other = ("open", "locked") if n % 2 else ("locked", "open")
    yield Problem(
        "latch", f"The {state} latch on device {code} receives a pulse. Reply locked or open.",
        single(target, f"A pulsed {state} latch becomes {target}.", f"{state} plus pulse gives {target}."),
        single(other, f"A pulsed {state} latch becomes {other}.", f"{state} plus pulse gives {other}."),
        f"The {inverse} latch has a red label.",
    )
    yield Problem(
        "priority", f"Carry out the Noma reorder rule on badges {[n, n+1, n+2]}. Return the new list.",
        single([n+2, n, n+1], "Move the last badge to the front and leave all others in order.",
               f"Move {n+2} ahead of {n} and {n+1}."),
        single([n+1, n+2, n], "Move the first badge to the back and leave all others in order.",
               f"Move {n} after {n+1} and {n+2}."),
        "An empty badge line stays empty.",
    )


def _degrees(n: int, offset: int) -> Solution:
    return Solution(9*n + offset, (
        ("Scale Celsius by nine fifths.", f"{5*n} × 9 ÷ 5 = {9*n}"),
        (f"Add {offset} to the scaled value to obtain Fahrenheit.", f"{9*n} + {offset} = {9*n+offset}"),
    ))
