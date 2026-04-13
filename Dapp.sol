// SPDX-License-Identifier: GPL-3.0
pragma solidity >=0.8.2 <0.9.0;

contract Dapp {

    // defining structs
    struct User {
        string name;
        uint id;
        bool exist;
    }

    struct JointAcc {
        uint user1;
        uint user2;
        uint totalBal;
        mapping(uint => uint) contri;  // uid -> contribution
        bool exist;
    }

    mapping(uint => User) public users; // mapping btw user id and user
    mapping(bytes32 => JointAcc) public accounts; //(uid1,uid2)->bytes32 helps fnd the corr joint acc
    mapping(uint => uint[]) public adj; // graph adj list

    function getKey(uint uid1, uint uid2) internal pure returns(bytes32) {
        // to be consistent with the ordering
        if (uid1 < uid2) {
            return keccak256(abi.encodePacked(uid1, uid2));
        } else {
            return keccak256(abi.encodePacked(uid2, uid1));
        }
    }
    
    // public functions that we needed to implement
    
    //1. Function to register the user
    function registerUser(uint id, string memory name) public returns (bool) {
        require(!users[id].exist, "User already registered");
        users[id] = User(name, id, true);
        return true;
    }

    //2. Function to create the joint account b/w 2 users
    function createAcc(uint uid1, uint uid2, uint amt1, uint amt2) public returns (bool) {
    
        require(users[uid1].exist && users[uid2].exist, "User not found");
        bytes32 key = getKey(uid1, uid2);
        require(!accounts[key].exist, "Account already exists");

        // must use storage ref since struct contains a mapping
        JointAcc storage acc = accounts[key];
        acc.user1 = uid1;
        acc.user2 = uid2;
        acc.totalBal = amt1 + amt2;
        acc.contri[uid1] = amt1;
        acc.contri[uid2] = amt2;
        acc.exist = true;

        adj[uid1].push(uid2);
        adj[uid2].push(uid1);
        return true;
    }
    
    // 3. Function to send a particular amt from user A to user B
    // Python calls this hop-by-hop: sendAmount(A,B,amt), sendAmount(B,C,amt), etc.
    function sendAmount(uint uid1, uint uid2, uint amt) public returns (bool) {
        require(users[uid1].exist && users[uid2].exist, "User not found");
        bytes32 key = getKey(uid1, uid2);
        require(accounts[key].exist, "No joint account between users");

        JointAcc storage acc = accounts[key];
        if (acc.contri[uid1] < amt) return false;  // insufficient balance

        acc.contri[uid1] -= amt;
        acc.contri[uid2] += amt;
        return true;
    }
    
    // 4. Function to close the joint account
    function closeAccount(uint uid1, uint uid2) public returns (bool) {
        bytes32 key = getKey(uid1, uid2);
        require(accounts[key].exist, "Account does not exist");

        // zero out contri before deleting
        JointAcc storage acc = accounts[key];
        acc.contri[acc.user1] = 0;
        acc.contri[acc.user2] = 0;
        delete accounts[key];

        _removeAdj(uid1, uid2);
        _removeAdj(uid2, uid1);
        return true;
    }

    // helper function: to clean adj matrix when a joint account gets deleted
    function _removeAdj(uint uid, uint toRemove) internal {
        uint[] storage list = adj[uid];
        for (uint i = 0; i < list.length; i++) {
            if (list[i] == toRemove) {
                list[i] = list[list.length - 1];
                list.pop();
                return;
            }
        }
    }

    // view helpers
    function getContribution(uint uid1, uint uid2, uint uid) public view returns (uint) {
        return accounts[getKey(uid1, uid2)].contri[uid];
    }

    function getNeighbors(uint uid) public view returns (uint[] memory) {
        return adj[uid];
    }
}

