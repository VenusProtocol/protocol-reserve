/*
 * ERC20 model for every token the contracts call: plain balances and allowances, no fee, rebase or hook.
 *
 * Every transfer moves exactly the amount, or reverts on a short balance or allowance. `tokenFailsG[token]` lets a
 * token revert for any other reason (for example a pause), so no rule gets a working token for free. `balanceOf`
 * never reverts and never changes anything.
 * The SafeERC20Upgradeable wrappers are replaced as well, because their low-level calls hide the selector from the
 * prover. `executingContract` is the contract whose storage the code runs on.
 * `tokenSentG` adds up what each account sent to each other account, so a rule can name who was paid even when the
 * receiver moves the tokens on in the same call.
 */

methods {
    function _.balanceOf(address account) external => tokenBalanceG[calledContract][account] expect uint256;
    function _.allowance(address owner, address spender) external
        => tokenAllowanceG[calledContract][owner][spender] expect uint256;
    function _.approve(address spender, uint256 amount) external with (env e)
        => tokenApproveOk(calledContract, e.msg.sender, spender, amount) expect bool;
    function _.transfer(address to, uint256 amount) external with (env e)
        => tokenTransferOk(calledContract, e.msg.sender, to, amount) expect bool;
    function _.transferFrom(address from, address to, uint256 amount) external with (env e)
        => tokenTransferFromOk(calledContract, e.msg.sender, from, to, amount) expect bool;

    function _.safeTransfer(address token, address to, uint256 amount) internal
        => tokenTransfer(token, executingContract, to, amount) expect void;
    function _.safeTransferFrom(address token, address from, address to, uint256 amount) internal
        => tokenTransferFrom(token, executingContract, from, to, amount) expect void;
    function _.forceApprove(address token, address spender, uint256 amount) internal
        => tokenApprove(token, executingContract, spender, amount) expect void;
}

/// Per token and account
ghost mapping(address => mapping(address => uint256)) tokenBalanceG;
/// Per token, owner and spender
ghost mapping(address => mapping(address => mapping(address => uint256))) tokenAllowanceG;
/// Per token, sender and receiver: everything sent so far
ghost mapping(address => mapping(address => mapping(address => mathint))) tokenSentG;
persistent ghost mapping(address => bool) tokenFailsG;
/// The token reports a failure by returning false. The Safe wrappers turn that into a revert, which `tokenFailsG` covers.
/// Code that calls the token without them can miss it
persistent ghost mapping(address => bool) tokenSaysFalseG;

function tokenTransfer(address token, address from, address to, uint256 amount) {
    if (tokenFailsG[token] || to == 0 || tokenBalanceG[token][from] < amount) {
        revert();
    }
    tokenBalanceG[token][from] = assert_uint256(tokenBalanceG[token][from] - amount);
    // Balances of a standard token add up to a total supply that fits in uint256
    tokenBalanceG[token][to] = require_uint256(tokenBalanceG[token][to] + amount);
    tokenSentG[token][from][to] = tokenSentG[token][from][to] + amount;
}

/// Lowers the allowance by `amount`, or reverts when it is short
function tokenSpendAllowance(address token, address owner, address spender, uint256 amount) {
    uint256 allowed = tokenAllowanceG[token][owner][spender];
    if (allowed < amount) {
        revert();
    }
    // An unlimited allowance is not spent, as in OpenZeppelin ERC20 and VAI
    if (allowed != max_uint256) {
        tokenAllowanceG[token][owner][spender] = assert_uint256(allowed - amount);
    }
}

function tokenTransferFrom(address token, address spender, address from, address to, uint256 amount) {
    tokenSpendAllowance(token, from, spender, amount);
    tokenTransfer(token, from, to, amount);
}

function tokenApprove(address token, address owner, address spender, uint256 amount) {
    if (tokenFailsG[token]) {
        revert();
    }
    tokenAllowanceG[token][owner][spender] = amount;
}

/// The external calls also return true, or return false and move nothing
function tokenTransferOk(address token, address from, address to, uint256 amount) returns bool {
    if (tokenSaysFalseG[token]) {
        return false;
    }
    tokenTransfer(token, from, to, amount);
    return true;
}

function tokenTransferFromOk(address token, address spender, address from, address to, uint256 amount) returns bool {
    if (tokenSaysFalseG[token]) {
        return false;
    }
    tokenTransferFrom(token, spender, from, to, amount);
    return true;
}

function tokenApproveOk(address token, address owner, address spender, uint256 amount) returns bool {
    if (tokenSaysFalseG[token]) {
        return false;
    }
    tokenApprove(token, owner, spender, amount);
    return true;
}
