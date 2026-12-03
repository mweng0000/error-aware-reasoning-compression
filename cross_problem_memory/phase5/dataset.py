"""Deterministic, independently checked problems for ten mathematical families."""
from __future__ import annotations

import hashlib
import itertools
import json
import math
from fractions import Fraction as F
from pathlib import Path

from cross_problem_memory.consequential_errors_v1.build_dataset import solve as legacy_solve

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent / "consequential_errors_v1" / "calibration.json"
FAMILIES = ("geometry", "conditional_probability", "algebra", "combinatorics",
            "number_theory", "exponents_logarithms", "fractions", "statistics",
            "rate_problems", "inequalities")
LEGACY_FAMILIES = {"conditional_probability": "unequal_base_bayes",
                   "combinatorics": "overlapping_committee_rules",
                   "number_theory": "least_multiplicative_order",
                   "rate_problems": "changing_work_team"}
PRINCIPLES = {
    "geometry": ("Area scales with the square of a linear scale factor; subtract a cutout after scaling.", "Scaling area by the linear factor rather than its square."),
    "conditional_probability": ("Condition on the observed test result using positive counts from both condition strata in each group.", "Using test sensitivity for one community and false-positive rate for the other."),
    "algebra": ("Check candidates from a squared radical equation in the original equation and its sign restriction.", "Keeping an extraneous root introduced by squaring."),
    "combinatorics": ("Partition committees into disjoint cases for special members and group minima.", "Adding or multiplying overlapping committee cases without correcting double counts."),
    "number_theory": ("Find the least exponent satisfying the modular condition, not just an exponent known to work.", "Reporting a nonminimal period or a Fermat exponent as the least one."),
    "exponents_logarithms": ("Combine logarithms only on their valid positive domains and check algebraic candidates.", "Accepting a candidate outside the domain of an original logarithm."),
    "fractions": ("Apply each stated fraction to its stated current or original base in order.", "Applying a fraction of a remainder to the original whole."),
    "statistics": ("Recover group totals from each mean and count before combining groups.", "Averaging group means equally despite unequal group sizes."),
    "rate_problems": ("Account for work or distance completed in each stage before applying the later rate.", "Applying a later-stage rate to the whole task or omitting the earlier stage."),
    "inequalities": ("Reverse an inequality when dividing by a negative coefficient, then enforce integer bounds.", "Keeping the inequality direction when dividing by a negative number."),
}


def fmt(x: F | int) -> str:
    x = F(x)
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def checked(question: str, answer: F | int, independent: F | int, method: str) -> tuple[str, str, str]:
    if F(answer) != F(independent):
        raise ValueError(f"Independent verification failed: {question}")
    return question, fmt(answer), method


def generated(family: str, j: int) -> tuple[str, str, str]:
    """j is 0..29; three structural variants per family, with exact checks."""
    v = j % 3
    if family == "geometry":
        k = 2 + j % 3
        if v == 0:
            a, b, cut = 7+j, 5+j%6, 2+j%4
            q = f"A {a}-by-{b} rectangle is enlarged so every side is {k} times as long. A {cut}-by-{cut} square is then removed. What is the remaining area?"
            return checked(q, k*k*a*b-cut*cut, (k*a)*(k*b)-cut*cut, "Scaled dimensions and direct area subtraction")
        if v == 1:
            a, b, c, d = 8+2*j, 10+2*(j%5), 2+j%4, 4+j%4
            q = f"A right triangle has perpendicular legs {a} and {b}. A similar triangle with side scale {k} is made, then a right-triangular corner with legs {c} and {d} is cut away. What area remains?"
            return checked(q, F(k*k*a*b-c*d,2), F(k*a*k*b,2)-F(c*d,2), "Shoelace/half-base-times-height areas")
        a,b,h,c,d = 8+j,14+j,6+j%5,2+j%3,3+j%4
        q = f"A trapezoid has parallel bases {a} and {b} and height {h}. All lengths are scaled by {k}; a {c}-by-{d} rectangle is then removed. Find the remaining area."
        return checked(q,F((a+b)*h*k*k,2)-c*d,F(k*a+k*b,2)*(k*h)-c*d,"Direct scaled trapezoid dimensions")

    if family == "conditional_probability":
        na,nb = 700+50*j, 1300+75*j
        da,db = na//(5+j%3), nb//(8+j%4)
        s,f = F(3+j%4,4+j%4),F(1,12+j%5)
        if v == 0:
            a,b = s*da+f*(na-da),s*db+f*(nb-db)
            event="tests positive"
        elif v == 1:
            a,b = s*s*da+f*f*(na-da),s*s*db+f*f*(nb-db)
            event="tests positive on two conditionally independent administrations of the test"
        else:
            a,b = s*(1-s)*da+f*(1-f)*(na-da),s*(1-s)*db+f*(1-f)*(nb-db)
            event="tests positive and then negative on two conditionally independent administrations of the test"
        q=(f"Community A has {na} people, {da} with a condition; B has {nb} people, {db} with it. "
           f"A test is positive with probability {fmt(s)} given the condition and {fmt(f)} without it in either community. "
           f"A person is chosen uniformly from both communities and {event}. What is the probability the person is from A? Give an exact fraction.")
        pa=F(na,na+nb); pb=1-pa
        la=a/na; lb=b/nb
        return checked(q,a/(a+b),pa*la/(pa*la+pb*lb),"Expected positive-event counts and Bayes mixture")

    if family == "algebra":
        t,b=20+j,2+j%4
        if v==0:
            a=(t-b)**2-t
            q=f"Solve sqrt(x+{a}) = x-{b} over the reals. Give the sum of all valid solutions."
            roots=(t,2*b+1-t)
            valid=[x for x in roots if x-b>=0 and x+a==(x-b)**2]
        elif v==1:
            a=(t-b)**2-2*t
            q=f"Solve sqrt(2x+{a}) = x-{b} over the reals. Give the sum of all valid solutions."
            roots=(t,2*b+2-t)
            valid=[x for x in roots if x-b>=0 and 2*x+a==(x-b)**2]
        else:
            a=(2*t-b)**2-t
            q=f"Solve sqrt(x+{a}) = 2x-{b} over the reals. Give the sum of all valid solutions."
            roots=(F(t),F(4*b+1,4)-t)
            valid=[x for x in roots if 2*x-b>=0 and x+a==(2*x-b)**2]
        return checked(q,sum(valid,F(0)),t,"Quadratic candidate roots checked in the original radical equation")

    if family == "combinatorics":
        x,y,k=5+j//6,6+j%4,5+j%3
        if v==0: special="exactly one"; wanted=(1,); xmin,ymin=2,1
        elif v==1: special="at least one"; wanted=(1,2); xmin,ymin=2,1
        else: special="exactly one"; wanted=(1,); xmin,ymin=1,2
        q=(f"A club has {x} distinct X-members, {y} distinct Y-members, and two other distinct people P and Q. "
           f"How many unordered committees of {k} contain {special} of P and Q, at least {xmin} X-members, and at least {ymin} Y-members?")
        total=sum(math.comb(2,h)*math.comb(x,i)*math.comb(y,k-h-i)
                  for h in wanted for i in range(xmin,x+1) if ymin<=k-h-i<=y)
        members=tuple(range(x+y+2)); brute=sum(1 for c in itertools.combinations(members,k)
            if sum(z>=x+y for z in c) in wanted and sum(z<x for z in c)>=xmin
            and sum(x<=z<x+y for z in c)>=ymin)
        return checked(q,total,brute,"Disjoint combination cases and exhaustive committee enumeration")

    if family == "number_theory":
        primes=(17,19,29,37,41,43,53,59,61,67)
        p=primes[j%len(primes)]; base=2
        if v==0: target=1; step=1; expression=f"{base}^k is congruent to 1 modulo {p}"
        elif v==1: target=1; step=2; expression=f"{base}^(2k) is congruent to 1 modulo {p}"
        else: target=p-1; step=1; expression=f"{base}^k is congruent to -1 modulo {p}"
        q=f"Find the smallest positive integer k such that {expression}. Give the least k, not just an exponent known to work."
        ans=next(k for k in range(1,p+1) if pow(base,step*k,p)==target)
        value=1; independent=None
        for k in range(1,p+1):
            for _ in range(step): value=value*base%p
            if value==target: independent=k; break
        return checked(q,ans,independent,"Modular exponent search and independent repeated multiplication")

    if family == "exponents_logarithms":
        t=35+j; u=2**(1+j%2); w=2**(2+j%2); a=t-u; c=t-w
        if v==1:
            a=t-4*w; c=t-w
            q=f"Solve log_2(x-{a}) - log_2(x-{c}) = 2 over the reals. Give the sum of all valid solutions."
            candidate=F(4*c-a,3)
            valid=[candidate] if candidate>max(a,c) and F(candidate-a,candidate-c)==4 else []
        else:
            m=int(math.log2(u*w))
            q=(f"Solve log_2(x-{a}) + log_2(x-{c}) = {m} over the reals. "
               "Give the sum of all valid solutions after checking each logarithm's domain.")
            candidates=(F(t),F(a+c-t))
            valid=[z for z in candidates if z>max(a,c) and (z-a)*(z-c)==2**m]
        direct=sum(valid,F(0))
        # Independent bounded exact substitution search; all designed valid roots are integers.
        verified=[z for z in range(-20,t+30) if z>max(a,c) and
                  (F(z-a,z-c)==4 if v==1 else (z-a)*(z-c)==2**m)]
        return checked(q,direct,sum(verified),"Algebraic candidates and direct domain-restricted substitution")

    if family == "fractions":
        a,b,c=3+j%4,4+j%5,5+j%4
        if v==0:
            q=f"A tank starts full. {fmt(F(1,a))} is used, then {fmt(F(1,b))} of the remainder is used, then {fmt(F(1,c))} of what remains is used. What fraction of the original tank remains?"
            result=(1-F(1,a))*(1-F(1,b))*(1-F(1,c))
            check=F((a-1)*(b-1)*(c-1),a*b*c)
        elif v==1:
            q=f"A fund spends {fmt(F(1,a))} of its initial amount, then {fmt(F(1,b))} of the remainder. It receives a deposit equal to {fmt(F(1,c))} of its initial amount. What fraction of the initial amount is now in the fund?"
            result=(1-F(1,a))*(1-F(1,b))+F(1,c)
            check=F((a-1)*(b-1)*c+a*b,a*b*c)
        else:
            q=f"A tank has {fmt(F(1,a))} of its liquid removed, then {fmt(F(1,b))} of the remainder removed. Finally, an amount equal to {fmt(F(1,c))} of the liquid then remaining is added. What fraction of the original amount is in the tank?"
            result=(1-F(1,a))*(1-F(1,b))*(1+F(1,c))
            check=F((a-1)*(b-1)*(c+1),a*b*c)
        return checked(q,result,check,"Sequential fraction operations and common-denominator expansion")

    if family == "statistics":
        n1,n2=7+j%7,13+j%8; m1,m2=18+j%9,27+j%11
        if v==0:
            q=f"A class of {n1} students averages {m1} points; a different class of {n2} students averages {m2}. What is the combined mean? Give an exact value."
            groups=((n1,m1),(n2,m2))
        elif v==1:
            n3,m3=5+j%5,32+j%6
            q=f"Three disjoint groups have sizes {n1}, {n2}, {n3} and respective means {m1}, {m2}, {m3}. Find their combined mean exactly."
            groups=((n1,m1),(n2,m2),(n3,m3))
        else:
            add,score=2+j%3,35+j%7
            q=(f"Group A has {n1} scores averaging {m1}; group B has {n2} scores averaging {m2}. "
               f"Then {add} new scores, each equal to {score}, join group B. What is the combined mean of all scores now?")
            groups=((n1,m1),(n2,m2),(add,score))
        result=F(sum(n*m for n,m in groups),sum(n for n,_ in groups))
        expanded=[m for n,m in groups for _ in range(n)]
        return checked(q,result,F(sum(expanded),len(expanded)),"Weighted totals and explicit score-list expansion")

    if family == "rate_problems":
        if v==0:
            gap=110+7*j; slow=40+j%10; fast1=slow+8+j%4; fast2=slow+20+j%6; h=2+j%3
            q=(f"A vehicle moves at {slow} km/h. A second vehicle starts {gap} km behind it, moves at {fast1} km/h for {h} hours, "
               f"then at {fast2} km/h. They travel in the same direction. When, in hours from the start, does the second catch up? Give an exact value.")
            result=F(h)+F(gap-(fast1-slow)*h,fast2-slow)
            check=F(gap+(fast2-fast1)*h,fast2-slow)
        elif v==1:
            ta,tb,tc,h=8+j%5,14+j%6,10+j%5,2+j%2
            q=(f"A alone takes {ta} hours to finish a job, B {tb}, and C {tc}. A and B work for {h} hours; then B leaves and C joins A. "
               "How many hours from the start until the job is complete? Give an exact value.")
            result=F(h)+(1-F(h,ta)-F(h,tb))/(F(1,ta)+F(1,tc))
            check=F(h)+F(ta*tb-h*(ta+tb),ta*tb)*F(ta*tc,ta+tc)
        else:
            distance=80+5*j; out=25+j%7; back=35+j%8; pause=F(1,2)+F(j%3,4)
            q=(f"A traveler covers {distance} km outward at {out} km/h, pauses {fmt(pause)} hours, then returns the same distance "
               f"at {back} km/h. What is the total elapsed time? Give an exact value.")
            result=F(distance,out)+pause+F(distance,back)
            check=F(distance*(out+back),out*back)+pause
        return checked(q,result,check,"Stage-by-stage rates and independent common-denominator equation")

    if family == "inequalities":
        lo,hi=-12,35+(j//3)%7; b=2+j%5; threshold=3+j%10
        if v==0:
            a=threshold+b*(4+j%5)
            q=f"How many integers x in [{lo}, {hi}] satisfy {a}-{b}x < {threshold}?"
            analytic=sum(x>F(a-threshold,b) for x in range(lo,hi+1))
            brute=sum(a-b*x<threshold for x in range(lo,hi+1))
        elif v==1:
            a=4+j%7; c=2+j%4; d=3+j%8
            q=f"How many integers x in [{lo}, {hi}] satisfy ({a}-x)/{c} >= {d}?"
            analytic=sum(x<=a-c*d for x in range(lo,hi+1))
            brute=sum(F(a-x,c)>=d for x in range(lo,hi+1))
        else:
            a,c=20+j%9,2+j%5; d=5+j%8
            q=f"How many integers x in [{lo}, {hi}] satisfy {a}-{b}(x-{c}) <= {d}?"
            analytic=sum(x>=c+F(a-d,b) for x in range(lo,hi+1))
            brute=sum(a-b*(x-c)<=d for x in range(lo,hi+1))
        return checked(q,analytic,brute,"Reversed-sign analytic bound and independent integer enumeration")

    raise KeyError(family)


def canonical(data: object) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode("utf-8")


def rows(calibration_per_family: int, expand_families: tuple[str,...]=()) -> tuple[list[dict],list[dict]]:
    if calibration_per_family not in (10,20): raise ValueError("Calibration size must be 10 or 20")
    if set(expand_families)-set(FAMILIES): raise ValueError("Unknown expansion family")
    legacy={r["id"]:r for r in json.loads(LEGACY.read_text(encoding="utf-8"))}
    calibration=[]; evaluation=[]
    for family in FAMILIES:
        cases=[]
        source=LEGACY_FAMILIES.get(family)
        if source:
            for i in range(1,5):
                old=legacy[f"{source}_{i:02d}"]
                q,a,check=legacy_solve(source,tuple(old["parameters"]))
                if q!=old["question"] or fmt(a)!=old["answer"] or a!=check:
                    raise ValueError("Legacy mathematical verification mismatch")
                cases.append((q,fmt(a),"Existing exact solution and independent check",old["id"]))
        for j in range(30-len(cases)):
            q,a,method=generated(family,j)
            cases.append((q,a,method,None))
        if len(cases)!=30 or len({x[0] for x in cases})!=30:
            raise ValueError(f"Duplicate or missing questions in {family}")
        # The same held-out ten questions are used for either calibration size.
        if len({x[1] for x in cases[20:]})<6:
            raise ValueError(f"Too few distinct evaluation answers in {family}")
        principle,misconception=PRINCIPLES[family]
        for i,(q,a,method,old_id) in enumerate(cases):
            if 10<=i<20 and (calibration_per_family==10 or family not in expand_families): continue
            split="evaluation" if i>=20 else "calibration"
            row={"id":f"{family}_{i+1:02d}","family":family,"split":split,
                 "question":q,"answer":a,"expected_reasoning":principle,
                 "plausible_misconception":misconception,"verification_method":method,
                 "legacy_calibration_id":old_id}
            (evaluation if split=="evaluation" else calibration).append(row)
    assert len(calibration)==100+(10*len(expand_families) if calibration_per_family==20 else 0) and len(evaluation)==100
    if set(r["question"] for r in calibration)&set(r["question"] for r in evaluation):
        raise ValueError("Calibration/evaluation question overlap")
    return calibration,evaluation


def build(calibration_per_family: int=10, expand_families: tuple[str,...]=()) -> Path:
    if calibration_per_family==10 and expand_families: raise ValueError("Expansion requires calibration size 20")
    expand_families=tuple(sorted(set(expand_families)))
    calibration,evaluation=rows(calibration_per_family,expand_families)
    fingerprint=hashlib.sha256(canonical({"calibration":calibration,"evaluation":evaluation})).hexdigest()
    run=HERE/"runs"/fingerprint[:16]
    run.mkdir(parents=True,exist_ok=True)
    files={"calibration.json":calibration,"evaluation.json":evaluation}
    manifest={"version":1,"fingerprint":fingerprint,"calibration_per_family":calibration_per_family,
              "expand_families":list(expand_families),
              "family_count":10,"calibration_count":len(calibration),"evaluation_count":len(evaluation),
              "status":"frozen_before_inference"}
    for name,data in files.items():
        content=canonical(data); path=run/name
        if path.exists() and path.read_bytes()!=content: raise RuntimeError(f"Frozen file changed: {path}")
        path.write_bytes(content); manifest[name+"_sha256"]=hashlib.sha256(content).hexdigest()
    manifest_path=run/"manifest.json"; content=canonical(manifest)
    if manifest_path.exists() and manifest_path.read_bytes()!=content: raise RuntimeError("Frozen manifest changed")
    manifest_path.write_bytes(content)
    return run


def validate(run: Path) -> dict:
    manifest=json.loads((run/"manifest.json").read_text(encoding="utf-8"))
    for name in ("calibration.json","evaluation.json"):
        if hashlib.sha256((run/name).read_bytes()).hexdigest()!=manifest[name+"_sha256"]:
            raise ValueError(f"Frozen {name} differs from manifest")
    cal,ev=rows(manifest["calibration_per_family"],tuple(manifest["expand_families"]))
    if hashlib.sha256(canonical({"calibration":cal,"evaluation":ev})).hexdigest()!=manifest["fingerprint"]:
        raise ValueError("Dataset fingerprint mismatch")
    if (run/"calibration.json").read_bytes()!=canonical(cal) or (run/"evaluation.json").read_bytes()!=canonical(ev):
        raise ValueError("Dataset differs from independently generated reference")
    return manifest
