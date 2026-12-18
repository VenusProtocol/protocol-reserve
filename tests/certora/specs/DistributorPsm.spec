import "../helpers/DistributorPsmSetup.spec";

/*
 * TreasuryTokenBuybackDistributor, `convertVaiViaPsm`: it never reverts, pays the treasury or changes nothing, and
 * leaves no allowance. The amounts are in DistributorSizing.spec.
 *
 * The Peg Stability Module is the model of PsmSummary.spec, which follows the real `swapVAIForStable` and may fail for
 * any reason. The assumptions about the fixed addresses are in DistributorPsmSetup.spec. The conversion has no loop, so
 * `loop_iter` 2 cuts nothing off.
 */

/// `convertVaiViaPsm` reverts for nothing but BNB sent along, whatever the PSM, its oracle and the tokens do (the
/// `try` and `catch`)
rule convertNeverReverts(env e) {
    // `try this...` checks that the distributor has code, and it has: it is deployed
    require nativeCodesize[currentContract] != 0;
    convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    assert ran <=> e.msg.value == 0;
}

/// With VAI on the contract and a PSM that refuses the swap
rule convertNeverRevertsSatisfy(env e) {
    uint256 vai0 = heldVai();
    convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    satisfy ran && vai0 == 10^20 && psmFailsG[VAI_PSM()] && !psmMissingG[VAI_PSM()];
}

/// The conversion itself can only be called by the distributor (`_convertVaiViaPsm`, `OnlySelf`)
rule onlySelfRunsConversion(env e) {
    _convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    assert ran => e.msg.sender == currentContract && e.msg.value == 0;
}

/// Called by the distributor it converts
rule onlySelfRunsConversionSatisfy(env e) {
    conversionSetup();
    mathint paid0 = paidToTreasury();
    _convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    satisfy ran && e.msg.sender == currentContract && paidToTreasury() > paid0;
}

/// When the PSM pays, the stable token goes from the PSM to the treasury, the distributor loses exactly the VAI burned
/// plus the fee, and the PSM's allowance is 0 (`_convertVaiViaPsm`)
rule conversionPaysTreasury(env e) {
    conversionSetup();
    uint256 vai0 = heldVai();
    uint256 treasury0 = tokenBalanceG[STABLE_TOKEN()][TREASURY()];
    uint256 psm0 = tokenBalanceG[STABLE_TOKEN()][VAI_PSM()];
    mathint paid0 = paidToTreasury();
    mathint fee0 = feePaid();
    mathint burned0 = vaiBurnedG[currentContract];
    convertVaiViaPsm@withrevert(e);
    mathint paid = paidToTreasury() - paid0;
    mathint burned = vaiBurnedG[currentContract] - burned0;
    assert burned != 0 => paid > 0;
    assert paid != 0 => burned > 0 && heldVai() == vai0 - burned - (feePaid() - fee0);
    assert paid != 0 => vaiAllowance() == 0;
    assert tokenBalanceG[STABLE_TOKEN()][TREASURY()] == treasury0 + paid;
    assert tokenBalanceG[STABLE_TOKEN()][VAI_PSM()] == psm0 - paid;
}

/// With a fee
rule conversionPaysTreasurySatisfy(env e) {
    conversionSetup();
    uint256 vai0 = heldVai();
    mathint paid0 = paidToTreasury();
    mathint fee0 = feePaid();
    convertVaiViaPsm@withrevert(e);
    satisfy vai0 == 10^20 && psmFeeOutG[VAI_PSM()] == 100 && paidToTreasury() > paid0 && feePaid() > fee0
        && vaiAllowance() == 0;
}

/// When the PSM does not pay, no balance, no allowance and nothing sent changes, for any token and account: the
/// approval is undone with the failed call (the `catch` of `convertVaiViaPsm`)
rule failedConversionChangesNothing(env e, address token, address account, address other) {
    conversionSetup();
    mathint paid0 = paidToTreasury();
    uint256 balance0 = tokenBalanceG[token][account];
    uint256 allowance0 = tokenAllowanceG[token][account][other];
    mathint sent0 = tokenSentG[token][account][other];
    convertVaiViaPsm@withrevert(e);
    bool nothingPaid = paidToTreasury() == paid0;
    assert nothingPaid => tokenBalanceG[token][account] == balance0;
    assert nothingPaid => tokenAllowanceG[token][account][other] == allowance0;
    assert nothingPaid => tokenSentG[token][account][other] == sent0;
}

/// The PSM is short of the stable token, so it fails at its last step, after it took the VAI. An allowance from before
/// is still there
rule failedConversionChangesNothingSatisfy(env e) {
    conversionSetup();
    everythingWorks();
    // Scenario: 100 VAI at a price of one dollar with a fee of 1%, and a PSM without the stable token
    require heldVai() == 10^20 && psmFeeOutG[VAI_PSM()] == 100 && psmOneDollarG[VAI_PSM()] == 10^18;
    require stalePrice() == 10^18 && freshPrice() == 10^18;
    require tokenBalanceG[STABLE_TOKEN()][VAI_PSM()] == 1;
    uint256 allowance0 = vaiAllowance();
    convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    satisfy ran && heldVai() == 10^20 && allowance0 == 7 && vaiAllowance() == 7;
}

/// The conversion moves only VAI of the distributor, to the PSM's treasury or burned, and the stable token from the PSM
/// to the treasury. The only allowance it changes is the PSM's for VAI (`_convertVaiViaPsm`)
rule conversionTouchesNothingElse(env e, address token, address account, address spender) {
    conversionSetup();
    bool vaiParty = token == VAI() && (account == currentContract || account == psmTreasuryG[VAI_PSM()]);
    bool stableParty = token == STABLE_TOKEN() && (account == VAI_PSM() || account == TREASURY());
    bool psmAllowance = token == VAI() && account == currentContract && spender == VAI_PSM();
    uint256 balance0 = tokenBalanceG[token][account];
    uint256 allowance0 = tokenAllowanceG[token][account][spender];
    convertVaiViaPsm@withrevert(e);
    assert !vaiParty && !stableParty => tokenBalanceG[token][account] == balance0;
    assert !psmAllowance => tokenAllowanceG[token][account][spender] == allowance0;
}

/// Stable tokens the distributor holds stay there while its VAI is converted
rule conversionTouchesNothingElseSatisfy(env e) {
    conversionSetup();
    mathint paid0 = paidToTreasury();
    uint256 stable0 = tokenBalanceG[STABLE_TOKEN()][currentContract];
    convertVaiViaPsm@withrevert(e);
    satisfy stable0 > 0 && tokenBalanceG[STABLE_TOKEN()][currentContract] == stable0 && paidToTreasury() > paid0
        && TREASURY() != currentContract;
}
