import "AcmSummary.spec";
import "OracleSummary.spec";
import "RouterSummary.spec";
import "BuybackSetup.spec";

/*
 * What always holds for a TokenBuyback between transactions. Checked in BuybackState.spec, and used by the other
 * specs through `requireInvariant`.
 */

/// The buyback gives nobody an allowance on any token (TokenBuyback.sol:258 takes back what :256 gave)
invariant noAllowanceLeft()
    forall address token. forall address spender. tokenAllowanceG[token][currentContract][spender] == 0
    filtered { f -> !harnessOnly(f) }
    {
        preserved constructor() {
            // A contract that does not exist yet has approved nobody
            require forall address token. forall address spender. tokenAllowanceG[token][currentContract][spender] == 0;
        }
    }

/// Before `initialize` there is no owner, no manager and no usage, so `initialize` starts from no usage
invariant uninitializedIsBlank()
    currentContract._initialized == 0 => currentContract._owner == 0 && currentContract._pendingOwner == 0
        && currentContract._accessControlManager == 0 && usdConsumedInWindow() == 0
    filtered { f -> !harnessOnly(f) }
    {
        preserved with (env e) {
            // Address 0 sends no transaction
            require e.msg.sender != 0;
        }
    }

/// Once initialized, the manager, the cap and the slippage threshold are never 0
invariant settingsAreNonzero()
    currentContract._initialized == 1 => currentContract._accessControlManager != 0 && dailyCapUsd() != 0
        && slippageEventUsd() != 0
    filtered { f -> !harnessOnly(f) }

/// The constructor rejects address 0 for every fixed address (TokenBuyback.sol:157 to :160)
invariant addressesAreSet()
    DESTINATION() != 0 && BASE_ASSET() != 0 && PROTOCOL_SHARE_RESERVE() != 0 && RESILIENT_ORACLE() != 0
    filtered { f -> !harnessOnly(f) }

/// The recorded usage never passes the cap (TokenBuyback.sol:356, :397)
invariant usageWithinCap()
    usdConsumedInWindow() <= dailyCapUsd()
    filtered { f -> !harnessOnly(f) }
    {
        preserved initialize(address manager, uint256 cap, uint256 threshold) with (env e) {
            requireInvariant uninitializedIsBlank();
            // The proxy the code runs behind is a deployed contract
            require nativeCodesize[currentContract] != 0;
        }
    }

/// `lastUpdate` is never in the future. `now` is any time at or after the last transaction
invariant lastUpdateNotAhead(uint256 now)
    lastUpdate() <= now
    filtered { f -> !harnessOnly(f) }
    {
        preserved with (env e) {
            // Time never goes back: the transaction ran no later than `now`
            require e.block.timestamp <= now;
        }
    }

/// The recorded balance of a token is never above the real one, for a standard token
/// (TokenBuyback.sol, every write of `assetsReserves`)
invariant recordedWithinBalance(address token)
    assetsReserves(token) <= tokenBalanceG[token][currentContract]
    filtered { f -> !harnessOnly(f) }
    {
        preserved {
            requireInvariant noAllowanceLeft();
        }
    }
