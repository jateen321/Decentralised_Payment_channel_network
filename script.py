import random
import json
import numpy as np
import matplotlib.pyplot as plt
from collections import deque
from web3 import Web3

# connect to ganache
w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545"))
account = w3.eth.accounts[0]

print("connected:", w3.is_connected())
print("account:", account)
print("balance:", w3.eth.get_balance(account))

# loading contract
CONTRACT_ADDRESS = Web3.to_checksum_address("0x101e8a79a8bb5ca53da2c1d7c5bc3f51611937ce")
ABI = json.load(open("abi.json"))

contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=ABI)

# helper to send a transaction
def send_tx(fn):
    tx = fn.transact({"from": account, "gas": 300000})  #returns txn hash
    w3.eth.wait_for_transaction_receipt(tx)

# registering 100 users 
for i in range(100):
    send_tx(contract.functions.registerUser(i, f"user{i}"))

print("registered 100 users")

# building the graph 
# we need: connected + power law degree + exponential balances
# for off-chain processing
graph = {i: [] for i in range(100)}  # adjacency list
edges = set()
degree = [0] * 100

contributions = {}  # (min,max, node) -> balance

def add_edge(u, v):
    # exponential distribution wrt joint acc balance
    total = max(2, int(np.random.exponential(10)))
    a1, a2 = total // 2, total - total // 2

    graph[u].append(v)
    graph[v].append(u)
    degree[u] += 1
    degree[v] += 1
    edges.add((min(u,v), max(u,v)))

    # for each joint acc, how much money each end owns
    contributions[(min(u,v), max(u,v), u)] = a1
    contributions[(min(u,v), max(u,v), v)] = a2

    send_tx(contract.functions.createAcc(u, v, a1, a2))

# first build a chain 0-1-2-...-99 so graph is connected
for i in range(99):
    add_edge(i, i+1)

# then add extra edges using preferential attachment (gives power law)
for node in range(100):
    total_deg = sum(degree)
    probs = [d / total_deg for d in degree]

    added = 0
    while added < 3:  # try to add 3 extra edges per node
        target = np.random.choice(100, p=probs)
        if target == node:
            continue
        if (min(node, target), max(node, target)) in edges:
            continue
        add_edge(node, target)
        added += 1

print(f"graph built, {len(edges)} edges")

# bfs to find shortest path 

def bfs(src, dst):
    if src == dst:
        return [src]
    
    visited = {src}
    prev = {src: None}
    queue = deque([src])

    while queue:
        node = queue.popleft()
        for nb in graph[node]:
            if nb not in visited:
                visited.add(nb)
                prev[nb] = node
                if nb == dst:
                    path = []
                    cur = dst
                    while cur is not None:
                        path.append(cur)
                        cur = prev[cur]
                    return path[::-1]
                queue.append(nb)
    return []

# run 1000 transactions 
success = 0
ratios = []

for t in range(1, 1001):
    sender, receiver = random.sample(range(100), 2)
    path = bfs(sender, receiver)

    if not path:
        print(f"txn {t}: no path from {sender} to {receiver}")
        continue

    # check balances from python dict
    ok = True
    for i in range(len(path) - 1):
        a, b = path[i], path[i+1]
        key = (min(a,b), max(a,b), a) # keys depends on (smaller userid, larger userid) but we need to check the bal of the first encountered node
        if contributions.get(key, 0) < 1:
            ok = False
            break

    if ok:
        for i in range(len(path) - 1):
            a, b = path[i], path[i+1]
            send_tx(contract.functions.sendAmount(a, b, 1))
            # update python dict to stay in sync
            contributions[(min(a,b), max(a,b), a)] -= 1
            contributions[(min(a,b), max(a,b), b)] += 1
        success += 1
        print(f"txn {t}: success  {sender} -> {receiver}  via {path}")
    else:
        print(f"txn {t}: failed   {sender} -> {receiver}  insufficient balance")

    if t % 100 == 0:
        ratio = success / t
        ratios.append(ratio)
        print(f"\nafter {t} transactions: success ratio = {ratio:.2f}\n")
        
        
#Plot
plt.plot(range(100, 1001, 100), ratios, marker="o")
plt.xlabel("transactions")
plt.ylabel("success ratio")
plt.title("success ratio over 1000 transactions")
plt.grid(True)
plt.savefig("results.png")
plt.show()

# to plot the power law degree-distribution
from collections import Counter

degree_count = Counter(degree)

x = sorted(degree_count.keys())
y = [degree_count[d] for d in x]

plt.figure()
plt.bar(x, y)

plt.xlabel("Degree")
plt.ylabel("Number of Nodes")
plt.title("Degree Distribution")

plt.savefig("degree_histogram.png")
plt.close()

print(degree)
