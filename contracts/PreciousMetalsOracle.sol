// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// Minimal Chainlink AggregatorV3 interface (no external package dependency)
interface AggregatorV3Interface {
    function decimals() external view returns (uint8);
    function description() external view returns (string memory);
    function version() external view returns (uint256);
    function latestRoundData()
        external
        view
        returns (uint80 roundId, int256 answer, uint256 startedAt, uint256 updatedAt, uint80 answeredInRound);
}

// Minimal Pyth IPyth interface for on-chain price reads (Pyth SDK v2 compatible)
interface IPyth {
    function getPriceUnsafe(bytes32 id)
        external
        view
        returns (int64 price, uint64 conf, int32 expo, uint256 publishTime);

    function getUpdateFee(bytes[] calldata updateData) external view returns (uint256 feeAmount);

    function updatePriceFeeds(bytes[] calldata updateData) external payable;
}

interface IERC20Decimals {
    function balanceOf(address account) external view returns (uint256);
    function decimals() external view returns (uint8);
}

/// @title PreciousMetalsOracle
/// @notice Pricing oracle adapter for Community Trust gold/silver (XAU/USD, XAG/USD) reserves.
///         Supports Chainlink AggregatorV3 feeds and Pyth Network price feeds, normalizing all
///         prices to 18 decimals (USD per troy ounce) and validating freshness/positivity.
contract PreciousMetalsOracle {
    bytes32 public constant XAU_USD = "XAU/USD";
    bytes32 public constant XAG_USD = "XAG/USD";
    uint256 public constant PRICE_DECIMALS = 18;
    int32 private constant PRICE_DECIMALS_EXP = 18;

    enum FeedSource { Unset, Chainlink, Pyth }

    struct FeedConfig {
        FeedSource source;
        address chainlinkFeed;
        bytes32 pythPriceId;
    }

    address public owner;
    address public pyth;
    uint256 public maxStaleness = 3600; // 1 hour default
    mapping(bytes32 => FeedConfig) public feeds;

    event ChainlinkFeedConfigured(bytes32 indexed asset, address indexed feed);
    event PythFeedConfigured(bytes32 indexed asset, bytes32 indexed priceId);
    event PythAddressConfigured(address indexed pythAddress);
    event MaxStalenessUpdated(uint256 secondsAllowed);
    event OwnershipTransferred(address indexed previousOwner, address indexed newOwner);

    modifier onlyOwner() {
        require(msg.sender == owner, "Not oracle owner");
        _;
    }

    modifier validAsset(bytes32 asset) {
        require(asset == XAU_USD || asset == XAG_USD, "Unsupported asset");
        _;
    }

    constructor(address _pyth, uint256 _maxStaleness) {
        owner = msg.sender;
        emit OwnershipTransferred(address(0), msg.sender);
        if (_pyth != address(0)) {
            pyth = _pyth;
            emit PythAddressConfigured(_pyth);
        }
        if (_maxStaleness > 0) {
            maxStaleness = _maxStaleness;
            emit MaxStalenessUpdated(_maxStaleness);
        }
    }

    function transferOwnership(address newOwner) external onlyOwner {
        require(newOwner != address(0), "Invalid owner");
        emit OwnershipTransferred(owner, newOwner);
        owner = newOwner;
    }

    function setPythAddress(address _pyth) external onlyOwner {
        require(_pyth != address(0), "Invalid Pyth address");
        pyth = _pyth;
        emit PythAddressConfigured(_pyth);
    }

    function setMaxStaleness(uint256 _maxStaleness) external onlyOwner {
        require(_maxStaleness > 0, "Invalid staleness limit");
        maxStaleness = _maxStaleness;
        emit MaxStalenessUpdated(_maxStaleness);
    }

    /// @notice Configure a Chainlink AggregatorV3 feed for XAU/USD or XAG/USD.
    function setChainlinkFeed(bytes32 asset, address feed) external onlyOwner validAsset(asset) {
        require(feed != address(0), "Invalid feed address");
        // Verify the feed implements AggregatorV3 before accepting it.
        try AggregatorV3Interface(feed).decimals() returns (uint8) {} catch {
            revert("Invalid Chainlink feed");
        }
        try AggregatorV3Interface(feed).latestRoundData()
            returns (uint80, int256, uint256, uint256, uint80)
        {} catch {
            revert("Invalid Chainlink round");
        }
        feeds[asset] = FeedConfig({
            source: FeedSource.Chainlink,
            chainlinkFeed: feed,
            pythPriceId: bytes32(0)
        });
        emit ChainlinkFeedConfigured(asset, feed);
    }

    /// @notice Configure a Pyth Network price feed ID for XAU/USD or XAG/USD.
    function setPythFeed(bytes32 asset, bytes32 priceId) external onlyOwner validAsset(asset) {
        require(pyth != address(0), "Pyth address not set");
        require(priceId != bytes32(0), "Invalid Pyth price ID");
        feeds[asset] = FeedConfig({
            source: FeedSource.Pyth,
            chainlinkFeed: address(0),
            pythPriceId: priceId
        });
        emit PythFeedConfigured(asset, priceId);
    }

    /// @notice Push Pyth price updates on-chain, forwarding the exact required update fee.
    function refreshPythPriceFeeds(bytes[] calldata updateData) external payable {
        require(pyth != address(0), "Pyth address not set");
        uint256 fee = IPyth(pyth).getUpdateFee(updateData);
        require(msg.value >= fee, "Insufficient Pyth update fee");
        if (msg.value > fee) {
            (bool refunded, ) = payable(msg.sender).call{value: msg.value - fee}("");
            require(refunded, "Fee refund failed");
        }
        IPyth(pyth).updatePriceFeeds{value: fee}(updateData);
    }

    /// @notice Reads the current USD price per troy ounce for an asset, normalized to 18 decimals.
    function getPriceUsd18(bytes32 asset)
        public
        view
        validAsset(asset)
        returns (int256 priceUsd18, uint256 updatedAt, FeedSource source)
    {
        FeedConfig memory cfg = feeds[asset];
        require(cfg.source != FeedSource.Unset, "Oracle feed not configured");

        if (cfg.source == FeedSource.Chainlink) {
            AggregatorV3Interface feed = AggregatorV3Interface(cfg.chainlinkFeed);
            (uint80 roundId, int256 answer, , uint256 roundUpdatedAt, uint80 answeredInRound) =
                feed.latestRoundData();
            uint8 feedDecimals = feed.decimals();
            require(answer > 0, "Invalid Chainlink price");
            require(roundUpdatedAt > 0 && answeredInRound >= roundId, "Incomplete Chainlink round");
            require(block.timestamp - roundUpdatedAt <= maxStaleness, "Stale Chainlink price");

            if (feedDecimals <= PRICE_DECIMALS) {
                priceUsd18 = answer * int256(10 ** (PRICE_DECIMALS - feedDecimals));
            } else {
                priceUsd18 = answer / int256(10 ** (feedDecimals - PRICE_DECIMALS));
            }
            return (priceUsd18, roundUpdatedAt, FeedSource.Chainlink);
        }

        (int64 price, , int32 expo, uint256 publishTime) = IPyth(pyth).getPriceUnsafe(cfg.pythPriceId);
        require(price > 0, "Invalid Pyth price");
        require(publishTime > 0, "Missing Pyth publish time");
        require(block.timestamp - publishTime <= maxStaleness, "Stale Pyth price");
        require(expo >= -18 && expo <= 18, "Unsupported Pyth exponent");

        if (expo >= -PRICE_DECIMALS_EXP) {
            priceUsd18 = int256(price) * int256(10 ** uint32(PRICE_DECIMALS_EXP + expo));
        } else {
            priceUsd18 = int256(price) / int256(10 ** uint32(-PRICE_DECIMALS_EXP - expo));
            require(priceUsd18 > 0, "Pyth price underflow");
        }
        return (priceUsd18, publishTime, FeedSource.Pyth);
    }

    function getGoldPriceUsd18() external view returns (int256, uint256, FeedSource) {
        return getPriceUsd18(XAU_USD);
    }

    function getSilverPriceUsd18() external view returns (int256, uint256, FeedSource) {
        return getPriceUsd18(XAG_USD);
    }

    /// @notice Values a Community Trust's tokenized gold/silver reserves at live oracle prices.
    /// @dev Token balances are normalized so that 1e18 raw token units equal 1 troy ounce.
    function getReserveValuationUsd(address trust, address goldToken, address silverToken)
        external
        view
        returns (
            uint256 goldOunces18,
            uint256 silverOunces18,
            uint256 goldUsd18,
            uint256 silverUsd18,
            uint256 totalUsd18,
            uint256 goldUpdatedAt,
            uint256 silverUpdatedAt
        )
    {
        require(trust != address(0), "Invalid trust address");
        (int256 goldPrice, uint256 gUpdatedAt, ) = getPriceUsd18(XAU_USD);
        (int256 silverPrice, uint256 sUpdatedAt, ) = getPriceUsd18(XAG_USD);

        goldOunces18 = _ounces18(goldToken, trust);
        silverOunces18 = _ounces18(silverToken, trust);
        goldUsd18 = (goldOunces18 * uint256(goldPrice)) / (10 ** PRICE_DECIMALS);
        silverUsd18 = (silverOunces18 * uint256(silverPrice)) / (10 ** PRICE_DECIMALS);
        totalUsd18 = goldUsd18 + silverUsd18;
        return (goldOunces18, silverOunces18, goldUsd18, silverUsd18, totalUsd18, gUpdatedAt, sUpdatedAt);
    }

    function _ounces18(address token, address holder) internal view returns (uint256) {
        if (token == address(0)) return 0;
        uint256 balance = IERC20Decimals(token).balanceOf(holder);
        uint8 dec = IERC20Decimals(token).decimals();
        if (dec <= PRICE_DECIMALS) {
            return balance * (10 ** (PRICE_DECIMALS - dec));
        }
        return balance / (10 ** (dec - PRICE_DECIMALS));
    }
}
