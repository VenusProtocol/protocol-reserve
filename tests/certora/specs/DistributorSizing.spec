import "../helpers/DistributorPsmSetup.spec";
import "../helpers/Rounding.spec";

/*
 * TreasuryTokenBuybackDistributor, `_convertVaiViaPsm`: how much of the stable token it asks for, and when the Peg
 * Stability Module accepts that amount.
 *
 * With the held VAI `vai`, the PSM's fee in basis points `fee`, and the price `priceOut` (the higher of one dollar and
 * the oracle price), it asks for `vai * 10000 * 10^18 / ((10000 + fee) * priceOut)`, rounded down. It reads the price
 * before the PSM refreshes it. The PSM is the model of PsmSummary.spec, the assumptions are in
 * DistributorPsmSetup.spec. Quotients are stated with products, except where a rule only names an amount: there
 * they are divided like in the contract and the model, so the solver sees the same terms.
 *
 * Limit: `conversionRunsAtUnchangedPrice` takes a VAI balance and a price below 2^128, so no product overflows. The
 * other rules have no bound. The conversion has no loop, so `loop_iter` 2 cuts nothing off.
 */

/// `asked` is the amount the distributor should ask for with the price it reads
function isAskedAmount(mathint asked, mathint vai) returns bool {
    mathint priceOut = psmPriceOut(VAI_PSM(), stalePrice());
    return isFloor(asked, vai * 10000 * ONE(), (10000 + psmFeeOutG[VAI_PSM()]) * priceOut);
}

/// The same amount, divided like in the contract
function askedAmount(mathint vai) returns mathint {
    return vai * 10000 * ONE() / ((10000 + psmFeeOutG[VAI_PSM()]) * psmPriceOut(VAI_PSM(), stalePrice()));
}

/// The VAI the PSM burns for `asked` at the refreshed price, divided like in the model
function burnedFor(mathint asked) returns mathint {
    return asked * psmPriceOut(VAI_PSM(), freshPrice()) / ONE();
}

/// The PSM pays exactly the asked amount, sized with the price before the refresh (`stableOut` in `_convertVaiViaPsm`)
rule askedAmountIsExact(env e) {
    conversionSetup();
    uint256 vai0 = heldVai();
    mathint paid0 = paidToTreasury();
    convertVaiViaPsm@withrevert(e);
    mathint paid = paidToTreasury() - paid0;
    assert paid != 0 => isAskedAmount(paid, vai0);
}

/// The oracle price is above one dollar and falls with the refresh, so the old and the new price give two amounts
rule askedAmountIsExactSatisfy(env e) {
    conversionSetup();
    // Scenario in round numbers: 202 VAI, a fee of 1%, a price that falls from 2 dollars to 1
    require heldVai() == 202 * 10^18 && psmFeeOutG[VAI_PSM()] == 100 && psmOneDollarG[VAI_PSM()] == 10^18;
    require stalePrice() == 2 * 10^18 && freshPrice() == 10^18;
    mathint paid0 = paidToTreasury();
    convertVaiViaPsm@withrevert(e);
    satisfy paidToTreasury() == paid0 + 100 * 10^18;
}

/// With a price that did not change, the conversion goes through for exactly the asked amount: the PSM's balance check
/// never fails because of the sizing (`_convertVaiViaPsm`)
rule conversionRunsAtUnchangedPrice(env e) {
    conversionSetup();
    everythingWorks();
    require e.msg.sender == currentContract && e.msg.value == 0; // Scenario: called by `convertVaiViaPsm`
    require stalePrice() == freshPrice(); // Scenario: the refresh does not change the price
    require heldVai() < 2^128 && stalePrice() < 2^128; // Bound, see the header
    mathint asked = askedAmount(heldVai());
    mathint burned = burnedFor(asked);
    // Both checked as `sizingNeverNeedsMoreThanHeld`, for any price from 10^18 and any fee below 100%
    require asked * psmPriceOut(VAI_PSM(), stalePrice()) <= heldVai() * ONE();
    require burned + burned * psmFeeOutG[VAI_PSM()] / 10000 <= heldVai();
    require asked > 0; // Scenario: enough VAI for 1 wei of the stable token. Otherwise nothing happens
    // Scenario: the fee does not round down to 0. Otherwise see `feeRoundedToZeroKeepsVai`
    require psmFeeOutG[VAI_PSM()] == 0 || burned * psmFeeOutG[VAI_PSM()] >= 10000;
    require tokenBalanceG[STABLE_TOKEN()][VAI_PSM()] >= asked; // Scenario: the PSM can pay
    mathint paid0 = paidToTreasury();
    _convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    assert ran && paidToTreasury() == paid0 + asked;
}

/// The whole VAI balance is used up, the tightest case for the PSM's check
rule conversionRunsAtUnchangedPriceSatisfy(env e) {
    conversionSetup();
    everythingWorks();
    require e.msg.sender == currentContract && e.msg.value == 0; // Scenario: called by `convertVaiViaPsm`
    // Scenario in round numbers: 101 VAI, a fee of 1%, a price of one dollar
    require heldVai() == 101 * 10^18 && psmFeeOutG[VAI_PSM()] == 100 && psmOneDollarG[VAI_PSM()] == 10^18;
    require stalePrice() == 10^18 && freshPrice() == 10^18;
    mathint paid0 = paidToTreasury();
    _convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    satisfy ran && paidToTreasury() == paid0 + 100 * 10^18 && heldVai() == 0;
}

/// The math behind it, for any size of numbers: an amount rounded down at `priceRead` needs no more VAI than held,
/// burned part and fee together, at any price up to `priceRead` (the formulas of `_convertVaiViaPsm` and
/// `swapVAIForStable`)
rule sizingNeverNeedsMoreThanHeld(
    mathint vai, mathint fee, mathint priceRead, mathint priceCharged, mathint asked, mathint burned, mathint feeVai
) {
    // Scope: amounts are not negative, the fee is below 100%, and the price is at least
    // `ONE_DOLLAR`, which is 10^18 or more
    require vai >= 0 && asked >= 0 && burned >= 0 && feeVai >= 0 && fee >= 0 && fee < 10000;
    require priceCharged >= ONE() && priceCharged <= priceRead;
    // Names the three quotients
    require isFloor(asked, vai * 10000 * ONE(), (10000 + fee) * priceRead);
    require isFloor(burned, asked * priceCharged, ONE());
    require isFloor(feeVai, burned * fee, 10000);
    // Steps that lead to the last line
    assert asked * priceCharged <= asked * priceRead;
    assert burned * ONE() * (10000 + fee) <= asked * priceRead * (10000 + fee);
    assert (burned + feeVai) * 10000 <= burned * (10000 + fee);
    assert burned + feeVai <= vai;
    // The product the PSM computes is bounded too
    assert asked * priceCharged * 10000 <= asked * priceRead * (10000 + fee);
    assert asked * priceCharged <= vai * ONE();
}

/// All of the VAI is needed, so the bound cannot be lower
rule sizingNeverNeedsMoreThanHeldSatisfy(mathint vai, mathint fee, mathint priceRead, mathint asked, mathint burned,
    mathint feeVai) {
    // Scenario in round numbers
    require vai == 10100 && fee == 100 && priceRead == ONE();
    require isFloor(asked, vai * 10000 * ONE(), (10000 + fee) * priceRead);
    require isFloor(burned, asked * priceRead, ONE());
    require isFloor(feeVai, burned * fee, 10000);
    satisfy asked == 10000 && burned + feeVai == vai;
}

/// A price that rose so far that the PSM needs more VAI than held: the PSM refuses, the call still goes through, and
/// the VAI and the allowance stay (the `catch` of `convertVaiViaPsm`)
rule risenPriceKeepsVai(env e) {
    conversionSetup();
    require e.msg.value == 0; // Scenario: no BNB sent, the function is not payable
    uint256 vai0 = heldVai();
    mathint burned = burnedFor(askedAmount(vai0));
    // Scenario: burned part and fee at the new price are more than held
    require burned + burned * psmFeeOutG[VAI_PSM()] / 10000 > vai0;
    uint256 allowance0 = vaiAllowance();
    mathint paid0 = paidToTreasury();
    convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    assert ran;
    assert heldVai() == vai0 && vaiAllowance() == allowance0 && paidToTreasury() == paid0;
}

/// Nothing but the price stands in the way
rule risenPriceKeepsVaiSatisfy(env e) {
    conversionSetup();
    everythingWorks();
    // Scenario in round numbers: 101 VAI, a fee of 1%, a price that rises from 1 dollar to 2, and a PSM that can pay
    require heldVai() == 101 * 10^18 && psmFeeOutG[VAI_PSM()] == 100 && psmOneDollarG[VAI_PSM()] == 10^18;
    require stalePrice() == 10^18 && freshPrice() == 2 * 10^18;
    require tokenBalanceG[STABLE_TOKEN()][VAI_PSM()] == 10^30;
    convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    satisfy ran && heldVai() == 101 * 10^18 && tokenBalanceG[STABLE_TOKEN()][VAI_PSM()] == 10^30;
}

/// An amount so small that the PSM's fee rounds down to 0: the PSM refuses (`AmountTooSmall`), the call still goes
/// through, and the VAI and the allowance stay (the `catch` of `convertVaiViaPsm`)
rule feeRoundedToZeroKeepsVai(env e) {
    conversionSetup();
    require e.msg.value == 0; // Scenario: no BNB sent, the function is not payable
    uint256 vai0 = heldVai();
    mathint burned = burnedFor(askedAmount(vai0));
    // Scenario: there is a fee, and it rounds down to 0
    require psmFeeOutG[VAI_PSM()] != 0 && burned * psmFeeOutG[VAI_PSM()] < 10000;
    uint256 allowance0 = vaiAllowance();
    mathint paid0 = paidToTreasury();
    convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    assert ran;
    assert heldVai() == vai0 && vaiAllowance() == allowance0 && paidToTreasury() == paid0;
}

/// Nothing but the size stands in the way
rule feeRoundedToZeroKeepsVaiSatisfy(env e) {
    conversionSetup();
    everythingWorks();
    // Scenario in round numbers: 50 wei of VAI, a fee of 1%, a price of one dollar, and a PSM that can pay
    require heldVai() == 50 && psmFeeOutG[VAI_PSM()] == 100 && psmOneDollarG[VAI_PSM()] == 10^18;
    require stalePrice() == 10^18 && freshPrice() == 10^18;
    require tokenBalanceG[STABLE_TOKEN()][VAI_PSM()] == 10^30;
    convertVaiViaPsm@withrevert(e);
    bool ran = !lastReverted;
    satisfy ran && heldVai() == 50 && tokenBalanceG[STABLE_TOKEN()][VAI_PSM()] == 10^30;
}
