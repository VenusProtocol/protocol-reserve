import "../helpers/AcmSummary.spec";
import "../helpers/TokenSummary.spec";
import "../helpers/XvsVaultSummary.spec";
import "../helpers/XVSVaultTreasurySetup.spec";

/*
 * XVSVaultTreasury: how tokens leave it. XVS goes to the store of the XVS vault, and the owner can sweep. Who can
 * change the vault and the owner is in XVSVaultTreasuryAccess.spec.
 *
 * Tokens are the standard ones of TokenSummary.spec. The vault answers with any store or fails (XvsVaultSummary.spec),
 * and the Access Control Manager answers per caller and exact string (AcmSummary.spec). The contract has no loop
 * (`loop_iter` 2 covers the permission string of 21 characters).
 */

methods {
    function XVS_ADDRESS() external returns (address) envfree;
    function owner() external returns (address) envfree;
}

/// `fundXVSVault` goes through exactly for a caller allowed "fundXVSVault(uint256)", with a nonzero amount up to the
/// balance and a vault that names a nonzero store. It sends the exact amount of XVS there and moves nothing else
rule fundingIsExact(env e, uint256 amount, address anyToken, address account) {
    requireInvariant initializedContractIsSetUp();
    require currentContract._initialized == 1; // Scope: the live proxy, so the vault and the manager are set
    address xvs = XVS_ADDRESS();
    address vault = xvsVault();
    address store = xvsStoreG[vault];
    bool allowed = aclAllows(e.msg.sender, "fundXVSVault(uint256)");
    uint256 balance0 = tokenBalanceG[xvs][currentContract];
    uint256 storeBalance0 = tokenBalanceG[xvs][store];
    uint256 otherBalance0 = tokenBalanceG[anyToken][account];
    mathint sent0 = tokenSentG[xvs][currentContract][store];
    fundXVSVault@withrevert(e, amount);
    bool ran = !lastReverted;
    assert ran <=> e.msg.value == 0 && allowed && amount != 0 && amount <= balance0 && !vaultFailsG[vault]
        && store != 0 && !tokenFailsG[xvs];
    assert ran => tokenSentG[xvs][currentContract][store] == sent0 + amount && xvsVault() == vault;
    assert ran && store != currentContract => tokenBalanceG[xvs][currentContract] == balance0 - amount
        && tokenBalanceG[xvs][store] == storeBalance0 + amount;
    assert anyToken != xvs || (account != currentContract && account != store)
        => tokenBalanceG[anyToken][account] == otherBalance0;
    assert ran => currentContract._status == 1;
}

/// Part of the XVS goes to the store, for a caller who is not the owner
rule fundingIsExactSatisfy(env e, uint256 amount) {
    requireInvariant initializedContractIsSetUp();
    address xvs = XVS_ADDRESS();
    address store = xvsStoreG[xvsVault()];
    uint256 balance0 = tokenBalanceG[xvs][currentContract];
    fundXVSVault(e, amount);
    satisfy currentContract._initialized == 1 && e.msg.sender != owner() && store != currentContract
        && balance0 > amount && tokenBalanceG[xvs][currentContract] == balance0 - amount;
}

/// `sweepToken` goes through exactly for the owner, with a nonzero token, receiver and amount up to the balance, while
/// the lock is open. It sends the exact amount to the named receiver and moves nothing else
rule sweepIsExact(env e, address token, address to, uint256 amount, address anyToken, address account) {
    uint256 balance0 = tokenBalanceG[token][currentContract];
    uint256 receiverBalance0 = tokenBalanceG[token][to];
    uint256 otherBalance0 = tokenBalanceG[anyToken][account];
    mathint sent0 = tokenSentG[token][currentContract][to];
    address owner0 = owner();
    bool open = currentContract._status != 2;
    sweepToken@withrevert(e, token, to, amount);
    bool ran = !lastReverted;
    assert ran <=> e.msg.value == 0 && open && e.msg.sender == owner0 && token != 0 && to != 0 && amount != 0
        && amount <= balance0 && !tokenFailsG[token];
    assert ran => tokenSentG[token][currentContract][to] == sent0 + amount;
    assert ran && to != currentContract => tokenBalanceG[token][currentContract] == balance0 - amount
        && tokenBalanceG[token][to] == receiverBalance0 + amount;
    assert anyToken != token || (account != currentContract && account != to)
        => tokenBalanceG[anyToken][account] == otherBalance0;
    assert ran => currentContract._status == 1;
}

/// The owner sweeps part of the XVS to someone other than the store
rule sweepIsExactSatisfy(env e, address to, uint256 amount) {
    address xvs = XVS_ADDRESS();
    uint256 balance0 = tokenBalanceG[xvs][currentContract];
    sweepToken(e, xvs, to, amount);
    satisfy to != xvsStoreG[xvsVault()] && to != currentContract && e.msg.sender != 0 && balance0 > amount
        && tokenBalanceG[xvs][currentContract] == balance0 - amount;
}

/// Over every function: a token leaves only as XVS to the store of the vault, for an allowed caller, or by the owner's
/// sweep. Nobody ever gets an allowance. View functions are filtered: they change nothing
rule fundsLeaveOnlyToStoreOrBySweep(env e, method f, calldataarg args, address token, address receiver)
    filtered { f -> !f.isView && !f.isPure }
{
    address store0 = xvsStoreG[xvsVault()];
    address owner0 = owner();
    bool allowed = aclAllows(e.msg.sender, "fundXVSVault(uint256)");
    uint256 balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][receiver];
    uint256 allowance0 = tokenAllowanceG[token][currentContract][receiver];
    f(e, args);
    bool funded = f.selector == sig:fundXVSVault(uint256).selector && token == XVS_ADDRESS() && allowed;
    bool swept = f.selector == sig:sweepToken(address, address, uint256).selector && e.msg.sender == owner0;
    assert tokenSentG[token][currentContract][receiver] != sent0 => swept || (funded && receiver == store0);
    assert tokenBalanceG[token][currentContract] != balance0 => swept || funded;
    assert tokenAllowanceG[token][currentContract][receiver] == allowance0;
}

/// All of the XVS goes to the store
rule fundsLeaveOnlyToStoreOrBySweepSatisfy(env e, uint256 amount) {
    address xvs = XVS_ADDRESS();
    uint256 balance0 = tokenBalanceG[xvs][currentContract];
    fundXVSVault(e, amount);
    satisfy e.msg.sender != owner() && balance0 > 0 && tokenBalanceG[xvs][currentContract] == 0;
}

definition hasLock(method f) returns bool =
    f.selector == sig:fundXVSVault(uint256).selector
    || f.selector == sig:sweepToken(address, address, uint256).selector;

/// While one of the two functions that move tokens runs, both revert (`nonReentrant`)
rule closedLockRejectsBoth(env e, method f, calldataarg args) filtered { f -> hasLock(f) } {
    // Scenario: one of them is running (2 is the entered value of the guard)
    require currentContract._status == 2;
    f@withrevert(e, args);
    assert lastReverted;
}

/// With the lock open each goes through, and leaves the lock open
rule closedLockRejectsBothSatisfy(env e, method f, calldataarg args) filtered { f -> hasLock(f) } {
    uint256 status0 = currentContract._status;
    f(e, args);
    satisfy status0 == 1 && currentContract._status == 1;
}
