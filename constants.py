# constants.py
# Constants and default configurations for Robinhood Chain EVM Web3 MCP Server

NETWORKS = {
    "robinhood-mainnet": {
        "name": "Robinhood Chain Mainnet",
        "rpc_url": "https://rpc.mainnet.chain.robinhood.com",
        "chain_id": 4663,
        "symbol": "ETH",
        "explorer": "https://robinhoodchain.blockscout.com"
    },
    "robinhood-testnet": {
        "name": "Robinhood Chain Testnet",
        "rpc_url": "https://rpc.testnet.chain.robinhood.com",
        "chain_id": 46630,
        "symbol": "ETH",
        "explorer": "https://explorer.testnet.chain.robinhood.com"
    },
    "localhost": {
        "name": "Localhost Anvil/Hardhat",
        "rpc_url": "http://127.0.0.1:8545",
        "chain_id": 31337,
        "symbol": "ETH",
        "explorer": ""
    }
}

DEFAULT_NETWORK = "robinhood-mainnet"

# Canonical token addresses on Robinhood Chain Mainnet
TICKER_MAPPINGS = {
    # Stablecoin
    "USDG": "0x5fc5360D0400a0Fd4f2af552ADD042D716F1d168",
    # Tokenized stocks/ETFs
    "AAPL": "0xaF3D76f1834A1d425780943C99Ea8A608f8a93f9",
    "TSLA": "0x322F0929c4625eD5bAd873c95208D54E1c003b2d",
    # Add common fallback testnet mocks here if needed
}

# Precious metals oracle configuration (XAU/USD Gold, XAG/USD Silver).
# Chainlink proxy addresses below are the live Ethereum mainnet XAU/USD and XAG/USD feeds;
# Pyth price feed IDs are the canonical Hermes v2 metal feed IDs. On networks where these
# contracts are not deployed (e.g. Robinhood Chain), override via environment variables:
#   PRICE_ORACLE_ADDRESS, XAU_USD_FEED, XAG_USD_FEED, PYTH_ADDRESS, CGOLD_ADDRESS, CSILVER_ADDRESS
PYTH_XAU_USD_PRICE_ID = "0x765d2ba906dbc32ca17cc11f5310a89e9ee1f6420508c63861f2f8ba4ee34bb2"
PYTH_XAG_USD_PRICE_ID = "0xf2fb02c32b055c805e7238d628e5e9dadef274376114eb1f012337cabe93871e"

ORACLE_CONFIG = {
    "robinhood-mainnet": {
        "chainlink": {
            "XAU/USD": "0x214eD9Da11D2fbe465a6fc601a91E62EbEc1a0D6",
            "XAG/USD": "0x379589227b15F1a12195D3f2d90bBc9F31f95235"
        },
        "pyth": "0x4305FB66699C3B2705D6Cd3630E256D91d5A1A4E",
        "pyth_price_ids": {
            "XAU/USD": PYTH_XAU_USD_PRICE_ID,
            "XAG/USD": PYTH_XAG_USD_PRICE_ID
        },
        "max_staleness": 3600,
        "reserve_tokens": {
            "XAU/USD": None,  # Set CGOLD_ADDRESS once tokenized gold is deployed on-chain
            "XAG/USD": None   # Set CSILVER_ADDRESS once tokenized silver is deployed on-chain
        }
    },
    "robinhood-testnet": {
        "chainlink": {"XAU/USD": None, "XAG/USD": None},
        "pyth": None,
        "pyth_price_ids": {
            "XAU/USD": PYTH_XAU_USD_PRICE_ID,
            "XAG/USD": PYTH_XAG_USD_PRICE_ID
        },
        "max_staleness": 3600,
        "reserve_tokens": {"XAU/USD": None, "XAG/USD": None}
    },
    "localhost": {
        "chainlink": {"XAU/USD": None, "XAG/USD": None},
        "pyth": None,
        "pyth_price_ids": {
            "XAU/USD": PYTH_XAU_USD_PRICE_ID,
            "XAG/USD": PYTH_XAG_USD_PRICE_ID
        },
        "max_staleness": 3600,
        "reserve_tokens": {"XAU/USD": None, "XAG/USD": None}
    }
}

PRECIOUS_METALS = {
    "XAU/USD": {"symbol": "XAU/USD", "name": "Gold", "token_symbol": "cGOLD", "unit": "troy oz"},
    "XAG/USD": {"symbol": "XAG/USD", "name": "Silver", "token_symbol": "cSILVER", "unit": "troy oz"}
}

ORACLE_SYMBOL_ALIASES = {
    "XAU": "XAU/USD", "XAU/USD": "XAU/USD", "GOLD": "XAU/USD", "CGOLD": "XAU/USD",
    "XAG": "XAG/USD", "XAG/USD": "XAG/USD", "SILVER": "XAG/USD", "CSILVER": "XAG/USD"
}

# Minimal Chainlink AggregatorV3, Pyth IPyth and PreciousMetalsOracle ABIs
PREPACKAGED_ABIS_ORACLE = {
    "ChainlinkAggregator": [
        {"inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "stateMutability": "view", "type": "function"},
        {"inputs": [], "name": "description", "outputs": [{"name": "", "type": "string"}], "stateMutability": "view", "type": "function"},
        {"inputs": [], "name": "latestRoundData", "outputs": [
            {"name": "roundId", "type": "uint80"},
            {"name": "answer", "type": "int256"},
            {"name": "startedAt", "type": "uint256"},
            {"name": "updatedAt", "type": "uint256"},
            {"name": "answeredInRound", "type": "uint80"}
        ], "stateMutability": "view", "type": "function"}
    ],
    "PythIPyth": [
        {"inputs": [{"name": "id", "type": "bytes32"}], "name": "getPriceUnsafe", "outputs": [
            {"name": "price", "type": "int64"},
            {"name": "conf", "type": "uint64"},
            {"name": "expo", "type": "int32"},
            {"name": "publishTime", "type": "uint256"}
        ], "stateMutability": "view", "type": "function"},
        {"inputs": [{"name": "updateData", "type": "bytes[]"}], "name": "getUpdateFee", "outputs": [{"name": "feeAmount", "type": "uint256"}], "stateMutability": "view", "type": "function"},
        {"inputs": [{"name": "updateData", "type": "bytes[]"}], "name": "updatePriceFeeds", "outputs": [], "stateMutability": "payable", "type": "function"}
    ]
}

# Simple ABIs for standard ERC20 & swap integrations
PREPACKAGED_ABIS = {
    "ERC20": [
        {
            "constant": True,
            "inputs": [{"name": "_owner", "type": "address"}],
            "name": "balanceOf",
            "outputs": [{"name": "balance", "type": "uint256"}],
            "type": "function"
        },
        {
            "constant": False,
            "inputs": [{"name": "_to", "type": "address"}, {"name": "_value", "type": "uint256"}],
            "name": "transfer",
            "outputs": [{"name": "success", "type": "bool"}],
            "type": "function"
        },
        {
            "constant": False,
            "inputs": [{"name": "_spender", "type": "address"}, {"name": "_value", "type": "uint256"}],
            "name": "approve",
            "outputs": [{"name": "success", "type": "bool"}],
            "type": "function"
        },
        {
            "constant": True,
            "inputs": [{"name": "_owner", "type": "address"}, {"name": "_spender", "type": "address"}],
            "name": "allowance",
            "outputs": [{"name": "remaining", "type": "uint256"}],
            "type": "function"
        },
        {
            "constant": True,
            "inputs": [],
            "name": "decimals",
            "outputs": [{"name": "", "type": "uint8"}],
            "type": "function"
        },
        {
            "constant": True,
            "inputs": [],
            "name": "symbol",
            "outputs": [{"name": "", "type": "string"}],
            "type": "function"
        }
    ],
    # Placeholder for standard USDG Earn/Lending contract functions
    "USDG_EARN": [
        {
            "inputs": [{"name": "amount", "type": "uint256"}],
            "name": "deposit",
            "outputs": [],
            "stateMutability": "nonpayable",
            "type": "function"
        },
        {
            "inputs": [{"name": "amount", "type": "uint256"}],
            "name": "withdraw",
            "outputs": [],
            "stateMutability": "nonpayable",
            "type": "function"
        },
        {
            "inputs": [],
            "name": "claimYield",
            "outputs": [],
            "stateMutability": "nonpayable",
            "type": "function"
        }
    ],
    "MemeFactory": [
        {
            "inputs": [
                {"name": "name", "type": "string"},
                {"name": "symbol", "type": "string"},
                {"name": "supply", "type": "uint256"}
            ],
            "name": "deployMemeToken",
            "outputs": [{"name": "", "type": "address"}],
            "stateMutability": "payable",
            "type": "function"
        },
        {
            "inputs": [],
            "name": "getMemeCount",
            "outputs": [{"name": "", "type": "uint256"}],
            "stateMutability": "view",
            "type": "function"
        },
        {
            "inputs": [{"name": "", "type": "uint256"}],
            "name": "allMemeTokens",
            "outputs": [{"name": "", "type": "address"}],
            "stateMutability": "view",
            "type": "function"
        },
        {
            "inputs": [{"name": "tokenAddress", "type": "address"}],
            "name": "buyMemeToken",
            "outputs": [],
            "stateMutability": "payable",
            "type": "function"
        },
        {
            "inputs": [{"name": "", "type": "address"}],
            "name": "pools",
            "outputs": [
                {"name": "tokenAddress", "type": "address"},
                {"name": "tokenReserves", "type": "uint256"},
                {"name": "ethReserves", "type": "uint256"},
                {"name": "tradingActive", "type": "bool"}
            ],
            "stateMutability": "view",
            "type": "function"
        },
        {
            "inputs": [
                {"name": "tokenAddress", "type": "address"},
                {"name": "tokenAmount", "type": "uint256"}
            ],
            "name": "sellMemeToken",
            "outputs": [],
            "stateMutability": "nonpayable",
            "type": "function"
        }
    ],
    "PreciousMetalsOracle": [
        {"inputs": [], "name": "XAU_USD", "outputs": [{"name": "", "type": "bytes32"}], "stateMutability": "view", "type": "function"},
        {"inputs": [], "name": "XAG_USD", "outputs": [{"name": "", "type": "bytes32"}], "stateMutability": "view", "type": "function"},
        {"inputs": [], "name": "pyth", "outputs": [{"name": "", "type": "address"}], "stateMutability": "view", "type": "function"},
        {"inputs": [], "name": "maxStaleness", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
        {"inputs": [{"name": "asset", "type": "bytes32"}], "name": "getPriceUsd18", "outputs": [
            {"name": "priceUsd18", "type": "int256"},
            {"name": "updatedAt", "type": "uint256"},
            {"name": "source", "type": "uint8"}
        ], "stateMutability": "view", "type": "function"},
        {"inputs": [], "name": "getGoldPriceUsd18", "outputs": [
            {"name": "", "type": "int256"},
            {"name": "", "type": "uint256"},
            {"name": "", "type": "uint8"}
        ], "stateMutability": "view", "type": "function"},
        {"inputs": [], "name": "getSilverPriceUsd18", "outputs": [
            {"name": "", "type": "int256"},
            {"name": "", "type": "uint256"},
            {"name": "", "type": "uint8"}
        ], "stateMutability": "view", "type": "function"},
        {"inputs": [
            {"name": "trust", "type": "address"},
            {"name": "goldToken", "type": "address"},
            {"name": "silverToken", "type": "address"}
        ], "name": "getReserveValuationUsd", "outputs": [
            {"name": "goldOunces18", "type": "uint256"},
            {"name": "silverOunces18", "type": "uint256"},
            {"name": "goldUsd18", "type": "uint256"},
            {"name": "silverUsd18", "type": "uint256"},
            {"name": "totalUsd18", "type": "uint256"},
            {"name": "goldUpdatedAt", "type": "uint256"},
            {"name": "silverUpdatedAt", "type": "uint256"}
        ], "stateMutability": "view", "type": "function"},
        {"inputs": [
            {"name": "asset", "type": "bytes32"},
            {"name": "feed", "type": "address"}
        ], "name": "setChainlinkFeed", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
        {"inputs": [
            {"name": "asset", "type": "bytes32"},
            {"name": "priceId", "type": "bytes32"}
        ], "name": "setPythFeed", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
        {"inputs": [{"name": "_pyth", "type": "address"}], "name": "setPythAddress", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
        {"inputs": [{"name": "_maxStaleness", "type": "uint256"}], "name": "setMaxStaleness", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
        {"inputs": [{"name": "updateData", "type": "bytes[]"}], "name": "refreshPythPriceFeeds", "outputs": [], "stateMutability": "payable", "type": "function"},
        {"inputs": [{"name": "asset", "type": "bytes32"}], "name": "feeds", "outputs": [
            {"name": "source", "type": "uint8"},
            {"name": "chainlinkFeed", "type": "address"},
            {"name": "pythPriceId", "type": "bytes32"}
        ], "stateMutability": "view", "type": "function"}
    ]
}
PREPACKAGED_ABIS.update(PREPACKAGED_ABIS_ORACLE)
