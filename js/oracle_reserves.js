/* js/oracle_reserves.js
 * Live on-chain precious-metals oracle price feed & Trust Bank reserves valuation.
 * Reads XAU/USD (Gold) and XAG/USD (Silver) from PreciousMetalsOracle (Chainlink/Pyth)
 * or directly from Chainlink AggregatorV3 feeds, then computes USD reserve valuation.
 */

const ORACLE_RESERVES_CONFIG = {
    // Default Chainlink XAU/USD and XAG/USD Ethereum mainnet proxy feeds (override via UI/env)
    xauFeed: '0x214eD9Da11D2fbe465a6fc601a91E62EbEc1a0D6',
    xagFeed: '0x379589227b15F1a12195D3f2d90bBc9F31f95235',
    rpcUrl: 'https://rpc.mainnet.chain.robinhood.com',
    oracleAddress: '',
    trustAddress: '',
    goldToken: '',
    silverToken: '',
    maxStalenessSeconds: 3600,
    pollIntervalMs: 15000
};

const ORACLE_RESERVES_ABI = [
    'function getPriceUsd18(bytes32 asset) view returns (int256 priceUsd18, uint256 updatedAt, uint8 source)',
    'function getReserveValuationUsd(address trust, address goldToken, address silverToken) view returns (uint256 goldOunces18, uint256 silverOunces18, uint256 goldUsd18, uint256 silverUsd18, uint256 totalUsd18, uint256 goldUpdatedAt, uint256 silverUpdatedAt)'
];

const CHAINLINK_FEED_ABI = [
    'function decimals() view returns (uint8)',
    'function latestRoundData() view returns (uint80 roundId, int256 answer, uint256 startedAt, uint256 updatedAt, uint80 answeredInRound)'
];

const ERC20_RESERVE_ABI = [
    'function balanceOf(address account) view returns (uint256)',
    'function decimals() view returns (uint8)',
    'function symbol() view returns (string)'
];

function assetBytes32(symbol) {
    const raw = new TextEncoder().encode(symbol);
    const padded = new Uint8Array(32);
    padded.set(raw.slice(0, 32));
    return '0x' + Array.from(padded).map(b => b.toString(16).padStart(2, '0')).join('');
}

function oracleSourceLabel(code) {
    return Number(code) === 1 ? 'Chainlink' : Number(code) === 2 ? 'Pyth' : 'Unknown';
}

function scaleOraclePrice(rawAnswer, feedDecimals) {
    const dec = Number(feedDecimals);
    const raw = BigInt(rawAnswer);
    if (dec <= 18) return Number(raw * (10n ** BigInt(18 - dec))) / Math.pow(10, 18);
    return Number(raw / (10n ** BigInt(dec - 18))) / Math.pow(10, 18);
}

function computeReserveValuation(goldOunces, silverOunces, goldPrice, silverPrice) {
    const goldUsd = Number(goldOunces) * Number(goldPrice);
    const silverUsd = Number(silverOunces) * Number(silverPrice);
    return {
        goldUsd: Math.round(goldUsd * 100) / 100,
        silverUsd: Math.round(silverUsd * 100) / 100,
        totalUsd: Math.round((goldUsd + silverUsd) * 100) / 100
    };
}

function formatUsd(value) {
    return '$' + Number(value || 0).toLocaleString('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        ORACLE_RESERVES_CONFIG,
        oracleSourceLabel,
        scaleOraclePrice,
        computeReserveValuation,
        formatUsd
    };
}

if (typeof document !== 'undefined') {
    const ORACLE_STORAGE_KEYS = {
        oracleAddress: 'rh_oracle_address',
        trustAddress: 'rh_oracle_trust',
        goldToken: 'rh_oracle_cgold',
        silverToken: 'rh_oracle_csilver',
        xauFeed: 'rh_oracle_xau_feed',
        xagFeed: 'rh_oracle_xag_feed',
        rpcUrl: 'rh_oracle_rpc'
    };

    function loadReservesConfig() {
        const cfg = { ...ORACLE_RESERVES_CONFIG };
        for (const [field, key] of Object.entries(ORACLE_STORAGE_KEYS)) {
            const saved = localStorage.getItem(key);
            if (saved !== null) cfg[field] = saved.trim();
        }
        return cfg;
    }

    function setReservesText(id, text) {
        const el = document.getElementById(id);
        if (el) el.textContent = text;
    }

    function setReservesStatus(message, isError = false) {
        const el = document.getElementById('oracle-status');
        if (el) {
            el.textContent = message;
            el.style.color = isError ? 'var(--gold)' : 'var(--emerald)';
        }
    }

    async function readFeedPrice(provider, cfg, symbol) {
        const isGold = symbol === 'XAU/USD';
        if (cfg.oracleAddress) {
            const oracle = new ethers.Contract(cfg.oracleAddress, ORACLE_RESERVES_ABI, provider);
            const res = await oracle.getPriceUsd18(assetBytes32(symbol));
            return {
                price: Number(res.priceUsd18) / 1e18,
                updatedAt: Number(res.updatedAt),
                source: oracleSourceLabel(res.source)
            };
        }
        const feedAddress = isGold ? cfg.xauFeed : cfg.xagFeed;
        if (!feedAddress) throw new Error(`No ${symbol} oracle feed configured`);
        const feed = new ethers.Contract(feedAddress, CHAINLINK_FEED_ABI, provider);
        const [round, dec] = await Promise.all([feed.latestRoundData(), feed.decimals()]);
        return {
            price: scaleOraclePrice(round.answer, dec),
            updatedAt: Number(round.updatedAt),
            source: 'Chainlink'
        };
    }

    async function readTokenOunces(provider, tokenAddress, holderAddress) {
        if (!tokenAddress || !holderAddress) return 0;
        const token = new ethers.Contract(tokenAddress, ERC20_RESERVE_ABI, provider);
        const [raw, dec] = await Promise.all([token.balanceOf(holderAddress), token.decimals()]);
        return Number(raw) / Math.pow(10, Number(dec));
    }

    async function refreshTrustBankReserves() {
        const cfg = loadReservesConfig();
        try {
            if (typeof ethers === 'undefined') {
                throw new Error('ethers.js is not loaded');
            }
            if (!cfg.oracleAddress && !cfg.xauFeed && !cfg.xagFeed) {
                throw new Error('Configure PRICE_ORACLE_ADDRESS or Chainlink XAU/USD & XAG/USD feeds');
            }
            const provider = new ethers.JsonRpcProvider(cfg.rpcUrl);

            const [gold, silver] = await Promise.all([
                readFeedPrice(provider, cfg, 'XAU/USD'),
                readFeedPrice(provider, cfg, 'XAG/USD')
            ]);
            const [goldOunces, silverOunces] = await Promise.all([
                readTokenOunces(provider, cfg.goldToken, cfg.trustAddress),
                readTokenOunces(provider, cfg.silverToken, cfg.trustAddress)
            ]);
            const valuation = computeReserveValuation(goldOunces, silverOunces, gold.price, silver.price);
            const now = Math.floor(Date.now() / 1000);
            const isStale = [gold, silver].some(f => !f.updatedAt || (now - f.updatedAt) > cfg.maxStalenessSeconds);

            setReservesText('oracle-xau-price', formatUsd(gold.price) + ' / oz');
            setReservesText('oracle-xag-price', formatUsd(silver.price) + ' / oz');
            setReservesText('oracle-xau-source', gold.source + (now - gold.updatedAt > cfg.maxStalenessSeconds ? ' · STALE' : ' · LIVE'));
            setReservesText('oracle-xag-source', silver.source + (now - silver.updatedAt > cfg.maxStalenessSeconds ? ' · STALE' : ' · LIVE'));
            setReservesText('oracle-gold-ounces', goldOunces.toFixed(4) + ' oz');
            setReservesText('oracle-silver-ounces', silverOunces.toFixed(4) + ' oz');
            setReservesText('oracle-gold-usd', formatUsd(valuation.goldUsd));
            setReservesText('oracle-silver-usd', formatUsd(valuation.silverUsd));
            setReservesText('oracle-total-usd', formatUsd(valuation.totalUsd));
            setReservesText('oracle-updated', gold.updatedAt ? new Date(gold.updatedAt * 1000).toLocaleTimeString() : '—');
            setReservesStatus(
                isStale
                    ? '⚠️ Oracle price is stale — verify feed heartbeat'
                    : '🟢 Real-time oracle prices synced (' + gold.source + ' / ' + silver.source + ')',
                isStale
            );
        } catch (err) {
            setReservesText('oracle-xau-price', '—');
            setReservesText('oracle-xag-price', '—');
            setReservesText('oracle-gold-usd', '—');
            setReservesText('oracle-silver-usd', '—');
            setReservesText('oracle-total-usd', '—');
            setReservesStatus('⚠️ Oracle unavailable: ' + (err && err.message ? err.message : String(err)), true);
        }
    }

    function saveReservesConfigFromInputs() {
        for (const [field, key] of Object.entries(ORACLE_STORAGE_KEYS)) {
            const input = document.getElementById('oracle-cfg-' + field);
            if (input) localStorage.setItem(key, input.value.trim());
        }
        refreshTrustBankReserves();
        if (typeof showToast === 'function') showToast('Oracle configuration saved. Refreshing live reserves...', 'success');
    }

    window.refreshTrustBankReserves = refreshTrustBankReserves;
    window.saveReservesConfigFromInputs = saveReservesConfigFromInputs;

    window.addEventListener('DOMContentLoaded', () => {
        const cfg = loadReservesConfig();
        for (const [field] of Object.entries(ORACLE_STORAGE_KEYS)) {
            const input = document.getElementById('oracle-cfg-' + field);
            if (input) input.value = cfg[field] || '';
        }
        refreshTrustBankReserves();
        setInterval(refreshTrustBankReserves, ORACLE_RESERVES_CONFIG.pollIntervalMs);
    });
}
