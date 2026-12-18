import "../helpers/DistributorPsmSetup.spec";

/*
 * TreasuryTokenBuybackDistributor: the only ways a token can leave it, over every function, and that it leaves no
 * allowance behind.
 *
 * Tokens are the standard ones of TokenSummary.spec, the Peg Stability Module is the model of PsmSummary.spec, the
 * assumptions about the fixed addresses are in DistributorPsmSetup.spec.
 * Limit: `distribute` with at most two tokens (`loop_iter` 2).
 */

function isBuyback(address account) returns bool {
    return account == BTCB_BUYBACK() || account == ETH_BUYBACK() || account == XVS_BUYBACK()
        || account == USDT_BUYBACK() || account == USDC_BUYBACK() || account == U_BUYBACK();
}

definition isConversion(method f) returns bool =
    f.selector == sig:convertVaiViaPsm().selector || f.selector == sig:_convertVaiViaPsm().selector;

/// A token leaves only to one of the six buybacks by `distribute`, or as VAI into the PSM by the conversion: the fee to
/// the PSM's treasury, the rest burned. View functions are filtered: they change nothing
rule tokensLeaveOnlyToBuybacksOrPsm(env e, method f, calldataarg args, address token, address receiver)
    filtered { f -> !f.isView && !f.isPure }
{
    conversionSetup();
    uint256 balance0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][receiver];
    f@withrevert(e, args);
    bool distributes = f.selector == sig:distribute(address[]).selector;
    assert tokenSentG[token][currentContract][receiver] != sent0 => (distributes && isBuyback(receiver))
        || (isConversion(f) && token == VAI() && receiver == psmTreasuryG[VAI_PSM()]);
    assert tokenBalanceG[token][currentContract] < balance0 => distributes || (isConversion(f) && token == VAI());
}

/// VAI leaves by the conversion, part of it as the fee
rule tokensLeaveOnlyToBuybacksOrPsmSatisfy(env e) {
    conversionSetup();
    uint256 vai0 = heldVai();
    mathint fee0 = feePaid();
    convertVaiViaPsm@withrevert(e);
    satisfy heldVai() < vai0 && feePaid() > fee0;
}

/// No function leaves anyone an allowance it did not have: the only one ever changed is the PSM's for VAI, and that
/// ends at 0 (the second `forceApprove` of `_convertVaiViaPsm`). View functions are filtered: they change nothing
rule noAllowanceIsLeft(env e, method f, calldataarg args, address token, address spender)
    filtered { f -> !f.isView && !f.isPure }
{
    conversionSetup();
    uint256 allowance0 = tokenAllowanceG[token][currentContract][spender];
    f@withrevert(e, args);
    uint256 allowance1 = tokenAllowanceG[token][currentContract][spender];
    assert allowance1 != allowance0
        => allowance1 == 0 && isConversion(f) && token == VAI() && spender == VAI_PSM();
}

/// An old allowance is gone after a conversion that left some VAI unspent
rule noAllowanceIsLeftSatisfy(env e) {
    conversionSetup();
    uint256 allowance0 = vaiAllowance();
    mathint paid0 = paidToTreasury();
    convertVaiViaPsm@withrevert(e);
    satisfy allowance0 != 0 && vaiAllowance() == 0 && paidToTreasury() > paid0 && heldVai() > 0;
}
