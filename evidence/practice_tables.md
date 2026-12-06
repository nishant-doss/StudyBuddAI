# Practice tables (generated and verified by the checker)

Format: one row per line, cells separated by `|`, each cell `distance,predecessor`, blank once a node is in N', `inf` if unreachable.

## d1: Lecture graph, source u

Assignment text:
```
Run Dijkstra from u and give the table, then the forwarding table at u.
source: u
u-v 2
u-x 1
u-w 5
v-x 2
v-w 3
x-w 3
x-y 1
w-y 1
w-z 5
y-z 2
```

Correct table (copy this onto paper):
```
N' | v | w | x | y | z
u | 2,u | 5,u | 1,u | inf | inf
ux | 2,u | 4,x |  | 2,x | inf
uxv |  | 4,x |  | 2,x | inf
uxvy |  | 3,y |  |  | 4,y
uxvyw |  |  |  |  | 4,y
uxvywz |  |  |  |  | 
forward: v=v, w=x, x=x, y=x, z=x
```

## d2: Six nodes, a shortcut through a later node

Assignment text:
```
Run Dijkstra from a and give the table and forwarding table at a.
source: a
a-b 7
a-c 9
a-f 14
b-c 10
b-d 15
c-d 11
c-f 2
d-e 6
e-f 9
```

Correct table (copy this onto paper):
```
N' | b | c | d | e | f
a | 7,a | 9,a | inf | inf | 14,a
ab |  | 9,a | 22,b | inf | 14,a
abc |  |  | 20,c | inf | 11,c
abcf |  |  | 20,c | 20,f | 
abcfd |  |  |  | 20,f | 
abcfde |  |  |  |  | 
forward: b=b, c=c, d=c, e=c, f=c
```

## d3: Equal-cost paths (ties)

Assignment text:
```
Run Dijkstra from s. Several shortest paths tie; any valid one is fine.
source: s
s-a 1
s-b 1
a-c 2
b-c 2
a-d 4
c-d 1
```

Correct table (copy this onto paper):
```
N' | a | b | c | d
s | 1,s | 1,s | inf | inf
sa |  | 1,s | 3,a | 5,a
sab |  |  | 3,a | 5,a
sabc |  |  |  | 4,c
sabcd |  |  |  | 
forward: a=a, b=b, c=a, d=a
```

## d4: Unreachable node

Assignment text:
```
Run Dijkstra from p. One node cannot be reached.
source: p
p-q 3
p-r 6
q-r 2
q-s 4
t-u 1
```

Correct table (copy this onto paper):
```
N' | q | r | s | t | u
p | 3,p | 6,p | inf | inf | inf
pq |  | 5,q | 7,q | inf | inf
pqr |  |  | 7,q | inf | inf
pqrs |  |  |  | inf | inf
forward: q=q, r=q, s=q
```

## d5: Seven nodes, forwarding table only

Assignment text:
```
Run Dijkstra from g and give the forwarding table at g.
source: g
g-h 4
g-i 2
h-i 1
h-j 5
i-j 8
i-k 10
j-k 2
j-l 6
k-l 3
```

Correct table (copy this onto paper):
```
N' | h | i | j | k | l
g | 4,g | 2,g | inf | inf | inf
gi | 3,i |  | 10,i | 12,i | inf
gih |  |  | 8,h | 12,i | inf
gihj |  |  |  | 10,j | 14,j
gihjk |  |  |  |  | 13,k
gihjkl |  |  |  |  | 
forward: h=i, i=i, j=i, k=i, l=i
```
