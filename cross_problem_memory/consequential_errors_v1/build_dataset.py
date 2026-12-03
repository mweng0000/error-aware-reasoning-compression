"""Build and independently verify ten frozen problem families (40 + 60)."""
from __future__ import annotations

import hashlib
import itertools
import json
import math
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Four calibration parameters precede six evaluation parameters in each family.
SPECS = {
    "unequal_base_bayes": {
        "parameters": [(800,80,1200,240,75,10),(1500,150,500,200,80,5),(900,180,2100,210,70,8),(2000,100,1000,300,90,10),
                       (1200,120,1800,360,85,5),(750,150,2250,225,80,8),(2400,240,600,180,75,10),(1000,300,2000,200,80,5),(1800,90,1200,240,70,10),(1600,320,800,80,90,5)],
        "principle": "Compute each group's expected positive count from its diseased and nondiseased counts, then divide the requested group's positives by all positives.",
        "misconception": "Compare within-group positive rates directly and ignore unequal group sizes when conditioning on a positive result."
    },
    "conditional_without_replacement": {
        "parameters": [(6,8),(7,9),(8,6),(9,10),(10,7),(11,9),(12,8),(8,11),(13,7),(9,12)],
        "principle": "Use combinations for three draws without replacement; condition on at least one red before taking the probability of exactly two red.",
        "misconception": "Use the unconditional exactly-two-red probability or treat sequential draws as independent with replacement."
    },
    "overlapping_committee_rules": {
        "parameters": [(6,7,6),(7,6,6),(8,7,7),(7,8,7),(9,6,7),(8,9,8),(10,7,8),(9,10,8),(11,8,9),(10,9,9)],
        "principle": "Choose exactly one distinguished member, then count disjoint choices with at least two from group X and at least one from group Y.",
        "misconception": "Multiply overlapping restriction counts or omit the exactly-one distinguished choice, thereby double-counting or including invalid committees."
    },
    "rotational_multisets": {
        "parameters": [(8,3),(9,3),(10,4),(11,4),(12,5),(8,4),(9,4),(10,3),(11,5),(12,4)],
        "principle": "Use Burnside's lemma for rotations of a two-color circular arrangement; repeated colors can create nontrivial rotational stabilizers.",
        "misconception": "Divide the number of linear colorings by the number of positions even when some colorings have shorter rotational orbits."
    },
    "three_set_exactly_one": {
        "parameters": [(12,9,11,6,4,5,3,20),(15,10,8,7,5,4,2,18),(13,14,9,5,6,7,4,16),(18,12,10,8,7,6,5,22),
                       (14,11,15,7,8,5,4,19),(16,13,12,6,9,7,3,23),(17,15,10,8,6,9,5,21),(19,14,11,9,7,8,4,24),(20,12,16,7,10,6,5,25),(21,17,13,9,8,7,6,26)],
        "principle": "For exactly one of three sets, add the three set sizes, subtract twice each pairwise intersection, and add three times the triple intersection.",
        "misconception": "Use the union inclusion-exclusion formula as though it counted exactly one, or mishandle the triple overlap."
    },
    "two_stage_chase": {
        "parameters": [(90,48,54,72,2),(110,40,50,70,3),(96,45,57,69,2),(150,55,65,80,3),(120,42,54,78,2),(135,50,60,75,3),(140,44,56,84,2),(180,60,72,90,3),(160,52,60,76,4),(105,38,45,66,3)],
        "principle": "Update the starting gap during the first speed stage, then divide the remaining gap by the second-stage relative speed and add elapsed first-stage time.",
        "misconception": "Use one relative speed for the entire chase or forget the gap already closed before the speed change."
    },
    "changing_work_team": {
        "parameters": [(8,12,10,2),(9,15,12,2),(10,20,8,3),(12,18,9,2),(7,14,11,2),(8,16,12,3),(9,12,18,2),(10,15,12,3),(12,20,10,4),(11,22,14,3)],
        "principle": "Compute work completed by A and B before B leaves; A and C then finish the remaining fraction at their combined rate.",
        "misconception": "Apply the later team's rate to the entire job, or add completion times rather than rates."
    },
    "weighted_mpg": {
        "parameters": [(120,30,180,45),(150,25,100,40),(200,40,120,30),(180,36,240,60),(210,35,140,28),(160,32,240,48),(225,45,150,30),(280,40,120,24),(300,50,180,36),(270,45,120,40)],
        "principle": "For segments with different MPG, add gallons as distance divided by MPG, then divide total distance by total gallons.",
        "misconception": "Average the MPG figures directly or weight MPG by distance instead of combining fuel used."
    },
    "least_multiplicative_order": {
        "parameters": [(2,17),(2,31),(2,41),(3,13),(3,17),(4,17),(2,43),(3,31),(5,13),(4,31)],
        "principle": "The multiplicative order is the smallest positive k with a^k congruent to 1 modulo p; test divisors of p-1 rather than assuming p-1 is minimal.",
        "misconception": "Give p-1 from Fermat's theorem as the order without testing smaller divisors."
    },
    "reverse_compound_percent": {
        "parameters": [(120,25,20),(200,40,25),(150,20,10),(240,35,20),(180,50,30),(300,15,20),(250,60,25),(320,25,40),(400,30,15),(275,40,20)],
        "principle": "The final price equals original times (1+increase/100)(1-decrease/100); divide the final price by this product to recover original.",
        "misconception": "Undo percentage changes by simply subtracting the displayed rates or by using the original base for both steps."
    },
}


def fstr(value: Fraction | int) -> str:
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def solve(family: str, p: tuple[int, ...]) -> tuple[str, Fraction, Fraction]:
    if family == "unequal_base_bayes":
        na, da, nb, db, sensitivity, false_rate = p
        a_pos = Fraction(da*sensitivity + (na-da)*false_rate, 100)
        b_pos = Fraction(db*sensitivity + (nb-db)*false_rate, 100)
        q = (f"Community A has {na} residents, of whom {da} have a condition; community B has {nb} residents, of whom {db} have it. "
             f"The same test has a {sensitivity}% chance of a positive result for a person with the condition and a {false_rate}% chance for a person without it in either community. "
             "A person is chosen uniformly from the combined communities and tests positive. What is the probability this person is from community A? Give an exact fraction.")
        a = a_pos/(a_pos+b_pos)
        check = (Fraction(na,na+nb)*(Fraction(da,na)*Fraction(sensitivity,100)+(1-Fraction(da,na))*Fraction(false_rate,100)))/((a_pos+b_pos)/Fraction(na+nb))
    elif family == "conditional_without_replacement":
        r,b = p
        q = f"A bag holds {r} distinct red marbles and {b} distinct blue marbles. Three are drawn uniformly without replacement. Given that at least one drawn marble is red, what is the probability that exactly two are red? Give an exact fraction."
        a = Fraction(math.comb(r,2)*b, math.comb(r+b,3)-math.comb(b,3))
        # Enumerate ordered color sequences and condition on at least one red.
        total = (r+b)*(r+b-1)*(r+b-2)
        exact_two = 3*r*(r-1)*b
        no_red = b*(b-1)*(b-2)
        check = Fraction(exact_two,total-no_red)
    elif family == "overlapping_committee_rules":
        x,y,k = p
        q = (f"A club has {x} distinct X-members, {y} distinct Y-members, and two other distinct people P and Q. "
             f"How many unordered committees of {k} include exactly one of P and Q, at least two X-members, and at least one Y-member?")
        a = Fraction(2*sum(math.comb(x,i)*math.comb(y,k-1-i) for i in range(2,x+1) if 1 <= k-1-i <= y))
        # Independent inclusion-exclusion after choosing one distinguished person.
        n = x+y
        check = Fraction(2*(math.comb(n,k-1)-math.comb(y,k-1)-x*math.comb(y,k-2)-math.comb(x,k-1)))
    elif family == "rotational_multisets":
        n,k = p
        q = f"A circular necklace has {n} positions, with exactly {k} red beads and {n-k} blue beads. Beads of the same color are indistinguishable. Rotations count as identical, but reflections count as different. How many distinct necklaces are possible?"
        fixed_sum = 0
        for shift in range(n):
            g = math.gcd(n,shift)
            cycle_len = n//g
            if k % cycle_len == 0:
                fixed_sum += math.comb(g,k//cycle_len)
        a = Fraction(fixed_sum,n)
        # Exhaustive orbit enumeration, independent of Burnside's formula.
        orbit_reps = {min(tuple(int(i in red) for i in range(n))[s:]+tuple(int(i in red) for i in range(n))[:s] for s in range(n))
                      for red in itertools.combinations(range(n),k)}
        check = Fraction(len(orbit_reps))
    elif family == "three_set_exactly_one":
        ao,bo,co,ab,ac,bc,abc,none = p
        n = sum(p)
        A,B,C = ao+ab+ac+abc,bo+ab+bc+abc,co+ac+bc+abc
        AB,AC,BC = ab+abc,ac+abc,bc+abc
        q = (f"Among {n} surveyed people, {A} belong to set A, {B} to B, and {C} to C. "
             f"The pairwise intersection counts are |A intersection B|={AB}, |A intersection C|={AC}, and |B intersection C|={BC}; "
             f"{abc} belong to all three. How many people belong to exactly one of A, B, and C?")
        a = Fraction(A+B+C-2*(AB+AC+BC)+3*abc)
        check = Fraction(ao+bo+co)
    elif family == "two_stage_chase":
        gap, slow, fast1, fast2, h = p
        assert fast1 > slow and fast2 > slow and gap > (fast1-slow)*h
        q = (f"A slower vehicle travels steadily at {slow} km/h. At the same instant, a faster vehicle starts {gap} km behind it, "
             f"travels at {fast1} km/h for the first {h} hours, then immediately changes to {fast2} km/h. "
             "Both move in the same direction. How many hours after the start does the faster vehicle catch the slower one? Give an exact value.")
        a = Fraction(h)+Fraction(gap-(fast1-slow)*h,fast2-slow)
        check = Fraction(gap+(fast2-fast1)*h,fast2-slow)
    elif family == "changing_work_team":
        ta,tb,tc,h = p
        assert Fraction(h,ta)+Fraction(h,tb)<1
        q = (f"Worker A alone finishes a job in {ta} hours, B alone in {tb} hours, and C alone in {tc} hours. "
             f"A and B work together for exactly {h} hours. Then B leaves and C joins A, with no break. "
             "How many hours from the start until the job is finished? Give an exact value.")
        a = Fraction(h)+(1-Fraction(h,ta)-Fraction(h,tb))/(Fraction(1,ta)+Fraction(1,tc))
        check = Fraction(h)+(Fraction(ta*tb-h*(ta+tb),ta*tb))*Fraction(ta*tc,ta+tc)
    elif family == "weighted_mpg":
        d1,r1,d2,r2 = p
        q = (f"A car travels {d1} miles at {r1} miles per gallon, then {d2} miles at {r2} miles per gallon. "
             "What is its overall miles-per-gallon efficiency for the entire trip? Give an exact fraction or integer.")
        a = Fraction(d1+d2,1)/(Fraction(d1,r1)+Fraction(d2,r2))
        check = Fraction((d1+d2)*r1*r2,d1*r2+d2*r1)
    elif family == "least_multiplicative_order":
        base,mod = p
        assert math.gcd(base,mod)==1
        q = (f"What is the smallest positive integer k such that {base}^k is congruent to 1 modulo {mod}? "
             "Give the exact integer k, not merely an exponent known to work.")
        a = Fraction(next(i for i in range(1,mod) if pow(base,i,mod)==1))
        # A separate repeated-multiplication cycle calculation.
        value=1
        for i in range(1,mod):
            value=(value*base)%mod
            if value==1:
                break
        check=Fraction(i)
    elif family == "reverse_compound_percent":
        original,up,down = p
        final = Fraction(original)*(1+Fraction(up,100))*(1-Fraction(down,100))
        q = (f"A store raises a price by {up}% of its original value, then discounts the increased price by {down}%. "
             f"The final price is {fstr(final)} dollars. What was the original price in dollars? Give an exact value.")
        a = final/((1+Fraction(up,100))*(1-Fraction(down,100)))
        check = Fraction(original)
    else:
        raise KeyError(family)
    assert a==check,(family,p,a,check)
    return q,Fraction(a),Fraction(check)


def rows() -> tuple[list[dict],list[dict]]:
    cal,ev=[],[]
    for family,spec in SPECS.items():
        assert len(spec["parameters"])==10
        items=[]
        for i,p in enumerate(spec["parameters"]):
            q,a,_=solve(family,p)
            items.append({"id":f"{family}_{i+1:02d}","family":family,"split":"calibration" if i<4 else "evaluation",
                          "question":q,"answer":fstr(a),"parameters":list(p),
                          "expected_reasoning":spec["principle"],"plausible_misconception":spec["misconception"]})
        assert len({x["question"] for x in items})==10
        assert len({x["answer"] for x in items[4:]})>=4,(family,[x["answer"] for x in items[4:]])
        cal.extend(items[:4]);ev.extend(items[4:])
    assert len(cal)==40 and len(ev)==60
    return cal,ev


def canonical(data: object) -> bytes:
    return (json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode("utf-8")


def build() -> None:
    cal,ev=rows()
    manifest={"version":1,"calibration_count":40,"evaluation_count":60}
    for name,data in (("calibration.json",cal),("evaluation.json",ev)):
        path=HERE/name
        content=canonical(data)
        if path.exists() and path.read_bytes()!=content:
            raise RuntimeError(f"Refusing to alter frozen {path}")
        path.write_bytes(content)
        manifest[name+"_sha256"]=hashlib.sha256(content).hexdigest()
    (HERE/"dataset_manifest.json").write_bytes(canonical(manifest))
    print(json.dumps(manifest,indent=2))


if __name__=="__main__":
    build()
