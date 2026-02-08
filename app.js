// Variables globales
let currentData = null;

// Configuration Plotly par défaut
const plotlyConfig = {
    displayModeBar: true,
    displaylogo: false,
    modeBarButtonsToRemove: ['sendDataToCloud'],
    responsive: true
};

const plotlyLayout = {
    paper_bgcolor: '#1e1e1e',
    plot_bgcolor: '#000000',
    font: {
        color: '#ffffff',
        family: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif',
        size: 12
    },
    scene: {
        bgcolor: '#000000',
        xaxis: {
            gridcolor: '#333333',
            zerolinecolor: '#555555',
            color: '#ffffff'
        },
        yaxis: {
            gridcolor: '#333333',
            zerolinecolor: '#555555',
            color: '#ffffff'
        },
        zaxis: {
            gridcolor: '#333333',
            zerolinecolor: '#555555',
            color: '#ffffff'
        }
    },
    margin: { l: 50, r: 100, t: 30, b: 50 }
};

// Initialisation au chargement
document.addEventListener('DOMContentLoaded', () => {
    initializeEventListeners();
    updateSmoothValue();
    initializeScrollTop();
    initializeSearch();
});

// Base de données des symboles financiers
const FINANCIAL_SYMBOLS = [
    // Actions
    { symbol: 'AAPL', name: 'Apple Inc.', category: 'stocks', exchange: 'NASDAQ' },
    { symbol: 'MSFT', name: 'Microsoft Corporation', category: 'stocks', exchange: 'NASDAQ' },
    { symbol: 'GOOGL', name: 'Alphabet Inc.', category: 'stocks', exchange: 'NASDAQ' },
    { symbol: 'AMZN', name: 'Amazon.com Inc.', category: 'stocks', exchange: 'NASDAQ' },
    { symbol: 'TSLA', name: 'Tesla Inc.', category: 'stocks', exchange: 'NASDAQ' },
    { symbol: 'NVDA', name: 'NVIDIA Corporation', category: 'stocks', exchange: 'NASDAQ' },
    { symbol: 'META', name: 'Meta Platforms Inc.', category: 'stocks', exchange: 'NASDAQ' },
    { symbol: 'JPM', name: 'JPMorgan Chase & Co.', category: 'stocks', exchange: 'NYSE' },
    { symbol: 'V', name: 'Visa Inc.', category: 'stocks', exchange: 'NYSE' },
    { symbol: 'WMT', name: 'Walmart Inc.', category: 'stocks', exchange: 'NYSE' },
    { symbol: 'DIS', name: 'Walt Disney Company', category: 'stocks', exchange: 'NYSE' },
    { symbol: 'NFLX', name: 'Netflix Inc.', category: 'stocks', exchange: 'NASDAQ' },
    { symbol: 'BA', name: 'Boeing Company', category: 'stocks', exchange: 'NYSE' },
    { symbol: 'NKE', name: 'Nike Inc.', category: 'stocks', exchange: 'NYSE' },
    { symbol: 'INTC', name: 'Intel Corporation', category: 'stocks', exchange: 'NASDAQ' },
    
    // Crypto
    { symbol: 'BTC-USD', name: 'Bitcoin / U.S. Dollar', category: 'crypto', exchange: 'Crypto' },
    { symbol: 'ETH-USD', name: 'Ethereum / U.S. Dollar', category: 'crypto', exchange: 'Crypto' },
    { symbol: 'BNB-USD', name: 'Binance Coin / U.S. Dollar', category: 'crypto', exchange: 'Crypto' },
    { symbol: 'SOL-USD', name: 'Solana / U.S. Dollar', category: 'crypto', exchange: 'Crypto' },
    { symbol: 'XRP-USD', name: 'Ripple / U.S. Dollar', category: 'crypto', exchange: 'Crypto' },
    { symbol: 'ADA-USD', name: 'Cardano / U.S. Dollar', category: 'crypto', exchange: 'Crypto' },
    { symbol: 'DOGE-USD', name: 'Dogecoin / U.S. Dollar', category: 'crypto', exchange: 'Crypto' },
    { symbol: 'MATIC-USD', name: 'Polygon / U.S. Dollar', category: 'crypto', exchange: 'Crypto' },
    
    // Forex
    { symbol: 'EURUSD=X', name: 'Euro / US Dollar', category: 'forex', exchange: 'FX' },
    { symbol: 'GBPUSD=X', name: 'British Pound / US Dollar', category: 'forex', exchange: 'FX' },
    { symbol: 'USDJPY=X', name: 'US Dollar / Japanese Yen', category: 'forex', exchange: 'FX' },
    { symbol: 'AUDUSD=X', name: 'Australian Dollar / US Dollar', category: 'forex', exchange: 'FX' },
    { symbol: 'USDCAD=X', name: 'US Dollar / Canadian Dollar', category: 'forex', exchange: 'FX' },
    { symbol: 'USDCHF=X', name: 'US Dollar / Swiss Franc', category: 'forex', exchange: 'FX' },
    
    // Indices
    { symbol: '^GSPC', name: 'S&P 500', category: 'indices', exchange: 'INDEX' },
    { symbol: '^DJI', name: 'Dow Jones Industrial Average', category: 'indices', exchange: 'INDEX' },
    { symbol: '^IXIC', name: 'NASDAQ Composite', category: 'indices', exchange: 'INDEX' },
    { symbol: '^RUT', name: 'Russell 2000', category: 'indices', exchange: 'INDEX' },
    { symbol: '^FTSE', name: 'FTSE 100', category: 'indices', exchange: 'INDEX' },
    { symbol: '^N225', name: 'Nikkei 225', category: 'indices', exchange: 'INDEX' },
    
    // Commodities
    { symbol: 'GC=F', name: 'Gold Futures', category: 'commodities', exchange: 'COMEX' },
    { symbol: 'SI=F', name: 'Silver Futures', category: 'commodities', exchange: 'COMEX' },
    { symbol: 'CL=F', name: 'Crude Oil Futures', category: 'commodities', exchange: 'NYMEX' },
    { symbol: 'NG=F', name: 'Natural Gas Futures', category: 'commodities', exchange: 'NYMEX' }
];

// Initialiser la recherche
function initializeSearch() {
    const tickerInput = document.getElementById('ticker');
    const clearBtn = document.getElementById('clear-ticker');
    const dropdown = document.getElementById('search-dropdown');
    const resultsContainer = document.getElementById('search-results');
    
    let currentCategory = 'all';
    let searchTimeout;
    
    // Gérer l'input de recherche
    tickerInput.addEventListener('input', (e) => {
        const query = e.target.value.trim();
        
        // Afficher/masquer le bouton clear
        if (query) {
            clearBtn.classList.remove('hidden');
        } else {
            clearBtn.classList.add('hidden');
        }
        
        // Debounce de la recherche
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            if (query.length > 0) {
                performSearch(query, currentCategory);
                dropdown.classList.remove('hidden');
            } else {
                dropdown.classList.add('hidden');
            }
        }, 150);
    });
    
    // Focus sur l'input
    tickerInput.addEventListener('focus', () => {
        if (tickerInput.value.trim().length > 0) {
            dropdown.classList.remove('hidden');
            performSearch(tickerInput.value.trim(), currentCategory);
        }
    });
    
    // Clear button
    clearBtn.addEventListener('click', () => {
        tickerInput.value = '';
        clearBtn.classList.add('hidden');
        dropdown.classList.add('hidden');
        tickerInput.focus();
    });
    
    // Category buttons
    document.querySelectorAll('.category-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.category-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            currentCategory = btn.dataset.category;
            
            if (tickerInput.value.trim().length > 0) {
                performSearch(tickerInput.value.trim(), currentCategory);
            }
        });
    });
    
    // Fermer le dropdown si on clique en dehors
    document.addEventListener('click', (e) => {
        if (!e.target.closest('.search-wrapper')) {
            dropdown.classList.add('hidden');
        }
    });
}

// Effectuer la recherche
function performSearch(query, category) {
    const resultsContainer = document.getElementById('search-results');
    query = query.toLowerCase();
    
    // Filtrer les résultats
    let results = FINANCIAL_SYMBOLS.filter(symbol => {
        const matchesQuery = symbol.symbol.toLowerCase().includes(query) || 
                           symbol.name.toLowerCase().includes(query);
        const matchesCategory = category === 'all' || symbol.category === category;
        return matchesQuery && matchesCategory;
    });
    
    // Limiter à 20 résultats
    results = results.slice(0, 20);
    
    // Afficher les résultats
    if (results.length > 0) {
        resultsContainer.innerHTML = results.map(symbol => createResultItem(symbol)).join('');
        
        // Ajouter les event listeners
        resultsContainer.querySelectorAll('.search-result-item').forEach(item => {
            item.addEventListener('click', () => {
                selectSymbol(item.dataset.symbol);
            });
        });
    } else {
        resultsContainer.innerHTML = `
            <div class="search-no-results">
                <div class="search-no-results-icon">🔍</div>
                <div class="search-no-results-text">No results found for "${query}"</div>
            </div>
        `;
    }
}

// Créer un élément de résultat
function createResultItem(symbol) {
    const iconLetter = symbol.symbol.charAt(0).toUpperCase();
    
    return `
        <div class="search-result-item" data-symbol="${symbol.symbol}">
            <div class="search-result-icon ${symbol.category}">
                ${iconLetter}
            </div>
            <div class="search-result-info">
                <div class="search-result-symbol">${symbol.symbol}</div>
                <div class="search-result-name">${symbol.name}</div>
            </div>
            <div class="search-result-meta">
                <span class="search-result-exchange">${symbol.exchange}</span>
            </div>
        </div>
    `;
}

// Sélectionner un symbole
function selectSymbol(symbol) {
    document.getElementById('ticker').value = symbol;
    document.getElementById('search-dropdown').classList.add('hidden');
    document.getElementById('clear-ticker').classList.remove('hidden');
}

// Initialiser les event listeners
function initializeEventListeners() {
    document.getElementById('analyze-btn').addEventListener('click', runAnalysis);
    document.getElementById('export-btn').addEventListener('click', exportAnalysis);
    document.getElementById('smooth').addEventListener('input', updateSmoothValue);
}

// Mettre à jour la valeur du lissage
function updateSmoothValue() {
    const smoothValue = document.getElementById('smooth').value;
    document.getElementById('smooth-value').textContent = smoothValue;
}

// Initialiser le bouton de scroll
function initializeScrollTop() {
    const scrollBtn = document.getElementById('scroll-top');
    
    window.addEventListener('scroll', () => {
        if (window.scrollY > 300) {
            scrollBtn.style.display = 'flex';
        } else {
            scrollBtn.style.display = 'none';
        }
    });
    
    scrollBtn.addEventListener('click', () => {
        window.scrollTo({
            top: 0,
            behavior: 'smooth'
        });
    });
}

// Lancer l'analyse
async function runAnalysis() {
    const ticker = document.getElementById('ticker').value.trim().toUpperCase();
    const period = document.getElementById('period').value;
    const interval = document.getElementById('interval').value;
    const smooth = document.getElementById('smooth').value;
    
    if (!ticker) {
        showError('Please enter a ticker symbol');
        return;
    }
    
    // Afficher le loading
    document.getElementById('loading').classList.remove('hidden');
    document.getElementById('viz-container').classList.add('hidden');
    document.getElementById('stats-panel').classList.add('hidden');
    document.getElementById('export-btn').disabled = true;
    hideError();
    
    try {
        const response = await fetch('/analyze', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                ticker: ticker,
                period: period,
                interval: interval,
                smooth: smooth
            })
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || 'Analysis failed');
        }
        
        const result = await response.json();
        
        if (result.success) {
            currentData = result.data;
            displayResults(result.data, result.stats, result.insights, result.analysis);
            document.getElementById('export-btn').disabled = false;
        } else {
            throw new Error(result.error || 'Analysis failed');
        }
        
    } catch (error) {
        console.error('Error:', error);
        showError(`Analysis error: ${error.message}`);
    } finally {
        document.getElementById('loading').classList.add('hidden');
    }
}

// Afficher les résultats
function displayResults(data, stats, insights, analysis) {
    // Afficher le container de visualisation
    document.getElementById('viz-container').classList.remove('hidden');
    document.getElementById('stats-panel').classList.remove('hidden');
    document.getElementById('insights-panel').classList.remove('hidden');
    
    // Mettre à jour les statistiques
    document.getElementById('stat-asset').textContent = data.asset_name;
    document.getElementById('stat-points').textContent = stats.data_points.toLocaleString();
    document.getElementById('stat-price-range').textContent = `$${stats.price_min.toFixed(2)} - $${stats.price_max.toFixed(2)}`;
    document.getElementById('stat-vol-mean').textContent = `${(stats.vol_mean * 100).toFixed(2)}%`;
    document.getElementById('stat-vol-max').textContent = `${(stats.vol_max * 100).toFixed(2)}%`;
    document.getElementById('stat-resolution').textContent = stats.pressure_resolution;
    
    // Afficher les insights
    displayInsights(insights, analysis);
    
    // Créer les graphiques
    createPressureMap(data.pressure);
    createVolatilityScatter(data.scatter);
    createVolatilitySurface(data.surface);
    createPressureVolatilityScatter(data.pressure_vol);
    
    // Scroll vers les graphiques
    setTimeout(() => {
        document.getElementById('viz-container').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 100);
}

// Afficher les insights
function displayInsights(insights, analysis) {
    const container = document.getElementById('insights-container');
    
    if (!insights || insights.length === 0) {
        container.innerHTML = `
            <div class="insights-empty">
                <div class="insights-empty-icon">📊</div>
                <p>No significant insights detected for this analysis period.</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = insights.map(insight => createInsightCard(insight)).join('');
}

// Créer une carte d'insight
function createInsightCard(insight) {
    const severityClass = `severity-${insight.severity}`;
    const categoryBadge = insight.category ? 
        `<span class="insight-badge category-${insight.category}">${insight.category.replace('_', ' ')}</span>` : '';
    
    return `
        <div class="insight-card ${severityClass}" data-type="${insight.type}">
            <div class="insight-title">${insight.title}</div>
            <div class="insight-description">${insight.description}</div>
            ${categoryBadge}
        </div>
    `;
}

// Initialiser le toggle du guide
document.addEventListener('DOMContentLoaded', () => {
    const guideToggle = document.getElementById('guide-toggle');
    const guideContent = document.getElementById('interpretation-guide');
    
    if (guideToggle && guideContent) {
        guideToggle.addEventListener('click', () => {
            const isHidden = guideContent.classList.contains('hidden');
            
            if (isHidden) {
                guideContent.classList.remove('hidden');
                guideToggle.querySelector('.guide-text').textContent = 'Hide Interpretation Guide';
            } else {
                guideContent.classList.add('hidden');
                guideToggle.querySelector('.guide-text').textContent = 'Show Interpretation Guide';
            }
        });
    }
});


// Créer la carte de pression
function createPressureMap(data) {
    const trace = {
        type: 'surface',
        x: data.x,
        y: data.y,
        z: data.z,
        colorscale: 'Viridis',
        name: 'Pressure',
        showscale: true,
        colorbar: {
            title: { 
                text: 'Pressure', 
                font: { color: 'white', size: 11 },
                side: 'right'
            },
            x: 1.0,
            y: 0.5,
            len: 0.75,
            thickness: 20,
            tickfont: { color: 'white', size: 10 },
            bgcolor: 'rgba(0,0,0,0.5)',
            bordercolor: '#555555',
            borderwidth: 1,
            outlinecolor: '#333333',
            outlinewidth: 1
        },
        lighting: {
            ambient: 0.9,
            diffuse: 0.5,
            specular: 0.1,
            roughness: 0.9,
            fresnel: 0.0
        },
        lightposition: { x: 0, y: 0, z: 10000 },
        opacity: 0.95
    };
    
    const layout = {
        ...plotlyLayout,
        autosize: true,
        margin: { l: 10, r: 120, t: 20, b: 10 },
        scene: {
            ...plotlyLayout.scene,
            xaxis: { 
                ...plotlyLayout.scene.xaxis, 
                title: { text: 'Trading Time', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true,
                tickmode: data.tick_indices ? 'array' : 'auto',
                tickvals: data.tick_indices,
                ticktext: data.tick_labels
            },
            yaxis: { 
                ...plotlyLayout.scene.yaxis, 
                title: { text: 'Price (USD)', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            zaxis: { 
                ...plotlyLayout.scene.zaxis, 
                title: { text: 'Pressure Index', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            camera: {
                eye: { x: 1.6, y: 1.6, z: 1.3 },
                center: { x: 0, y: 0, z: -0.05 }
            },
            aspectmode: 'auto',
            bgcolor: '#000000'
        }
    };
    
    Plotly.newPlot('pressure-graph', [trace], layout, plotlyConfig);
}

// Créer le scatter de volatilité
function createVolatilityScatter(data) {
    const trace = {
        type: 'scatter3d',
        mode: 'lines+markers',
        x: data.x,
        y: data.y,
        z: data.z,
        name: 'Volatility Data',
        line: {
            color: data.z,
            colorscale: 'Viridis',
            width: 4
        },
        marker: {
            size: 4,
            color: data.z,
            colorscale: 'Viridis',
            showscale: true,
            colorbar: {
                title: { 
                    text: 'Volatility', 
                    font: { color: 'white', size: 11 },
                    side: 'right'
                },
                x: 1.0,
                y: 0.5,
                len: 0.75,
                thickness: 20,
                tickfont: { color: 'white', size: 10 },
                bgcolor: 'rgba(0,0,0,0.5)',
                bordercolor: '#555555',
                borderwidth: 1,
                outlinecolor: '#333333',
                outlinewidth: 1
            },
            line: { color: 'white', width: 0.5 }
        },
        text: data.dates ? data.dates.map((d, i) => 
            `Date: ${d}<br>Price: $${data.y[i].toFixed(2)}<br>Vol: ${(data.z[i] * 100).toFixed(2)}%`
        ) : [],
        hovertemplate: '%{text}<extra></extra>',
        showlegend: false
    };
    
    const layout = {
        ...plotlyLayout,
        autosize: true,
        margin: { l: 10, r: 120, t: 20, b: 10 },
        scene: {
            ...plotlyLayout.scene,
            xaxis: { 
                ...plotlyLayout.scene.xaxis, 
                title: { text: 'Time Index', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            yaxis: { 
                ...plotlyLayout.scene.yaxis, 
                title: { text: 'Price (USD)', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            zaxis: { 
                ...plotlyLayout.scene.zaxis, 
                title: { text: 'Volatility', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            camera: {
                eye: { x: 1.5, y: 1.5, z: 1.3 },
                center: { x: 0, y: 0, z: 0 }
            },
            aspectmode: 'auto',
            bgcolor: '#000000'
        }
    };
    
    Plotly.newPlot('scatter-graph', [trace], layout, plotlyConfig);
}

// Créer la surface de volatilité
function createVolatilitySurface(data) {
    const trace = {
        type: 'surface',
        x: data.x,
        y: data.y,
        z: data.z,
        colorscale: 'Viridis',
        name: 'Volatility Surface',
        showscale: true,
        colorbar: {
            title: { 
                text: 'Volatility', 
                font: { color: 'white', size: 11 },
                side: 'right'
            },
            x: 1.0,
            y: 0.5,
            len: 0.75,
            thickness: 20,
            tickfont: { color: 'white', size: 10 },
            bgcolor: 'rgba(0,0,0,0.5)',
            bordercolor: '#555555',
            borderwidth: 1,
            outlinecolor: '#333333',
            outlinewidth: 1
        },
        contours: {
            z: { 
                show: true, 
                usecolormap: true, 
                highlightcolor: '#FDE724', 
                project: { z: true }
            }
        },
        opacity: 0.95,
        lighting: {
            ambient: 0.9,
            diffuse: 0.5,
            specular: 0.1,
            roughness: 0.9,
            fresnel: 0.0
        },
        lightposition: { x: 0, y: 0, z: 10000 }
    };
    
    const layout = {
        ...plotlyLayout,
        autosize: true,
        margin: { l: 10, r: 120, t: 20, b: 10 },
        scene: {
            ...plotlyLayout.scene,
            xaxis: { 
                ...plotlyLayout.scene.xaxis, 
                title: { text: 'Time Index', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            yaxis: { 
                ...plotlyLayout.scene.yaxis, 
                title: { text: 'Price (USD)', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            zaxis: { 
                ...plotlyLayout.scene.zaxis, 
                title: { text: 'Volatility', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            camera: {
                eye: { x: 1.5, y: 1.5, z: 1.3 },
                center: { x: 0, y: 0, z: 0 }
            },
            aspectmode: 'auto',
            bgcolor: '#000000'
        }
    };
    
    Plotly.newPlot('surface-graph', [trace], layout, plotlyConfig);
}

// Créer la surface Pressure-Conditioned Volatility
function createPressureVolatilityScatter(data) {
    const trace = {
        type: 'surface',
        x: data.x,  // Pression grid
        y: data.y,  // Horizon temporel grid
        z: data.z,  // Volatilité grid
        name: 'Pressure-Volatility',
        colorscale: 'Viridis',
        showscale: true,
        colorbar: {
            title: { 
                text: 'Volatility', 
                font: { color: 'white', size: 11 },
                side: 'right'
            },
            x: 1.0,
            y: 0.5,
            len: 0.75,
            thickness: 20,
            tickfont: { color: 'white', size: 10 },
            bgcolor: 'rgba(0,0,0,0.5)',
            bordercolor: '#555555',
            borderwidth: 1,
            outlinecolor: '#333333',
            outlinewidth: 1
        },
        contours: {
            z: { 
                show: true, 
                usecolormap: true, 
                highlightcolor: '#FDE724', 
                project: { z: true }
            }
        },
        opacity: 0.95,
        lighting: {
            ambient: 0.9,
            diffuse: 0.5,
            specular: 0.1,
            roughness: 0.9,
            fresnel: 0.0
        },
        lightposition: { x: 0, y: 0, z: 10000 }
    };
    
    const layout = {
        ...plotlyLayout,
        autosize: true,
        margin: { l: 10, r: 120, t: 20, b: 10 },
        scene: {
            ...plotlyLayout.scene,
            xaxis: { 
                ...plotlyLayout.scene.xaxis, 
                title: { text: 'Pressure Index', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            yaxis: { 
                ...plotlyLayout.scene.yaxis, 
                title: { text: 'Time Horizon', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            zaxis: { 
                ...plotlyLayout.scene.zaxis, 
                title: { text: 'Volatility', font: { size: 11, color: 'white' } },
                backgroundcolor: '#1a1a1a',
                gridcolor: '#404040',
                showbackground: true
            },
            camera: {
                eye: { x: 1.5, y: 1.5, z: 1.3 },
                center: { x: 0, y: 0, z: 0 }
            },
            aspectmode: 'auto',
            bgcolor: '#000000'
        }
    };
    
    Plotly.newPlot('pressure-vol-graph', [trace], layout, plotlyConfig);
}

// Exporter l'analyse
async function exportAnalysis() {
    const ticker = document.getElementById('ticker').value.trim().toUpperCase();
    const period = document.getElementById('period').value;
    const interval = document.getElementById('interval').value;
    const smooth = document.getElementById('smooth').value;
    
    try {
        const response = await fetch('/export', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                ticker: ticker,
                period: period,
                interval: interval,
                smooth: smooth
            })
        });
        
        if (!response.ok) {
            throw new Error('Export error');
        }
        
        // Télécharger le fichier
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        a.download = `${ticker}_analysis_${new Date().toISOString().split('T')[0]}.html`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        
        showSuccess('Export successful!');
        
    } catch (error) {
        console.error('Error:', error);
        showError(`Export error: ${error.message}`);
    }
}

// Afficher une erreur
function showError(message) {
    const errorDiv = document.getElementById('error-message');
    errorDiv.textContent = '✗ ' + message;
    errorDiv.classList.remove('hidden');
    
    // Auto-masquer après 5 secondes
    setTimeout(() => {
        errorDiv.classList.add('hidden');
    }, 5000);
}

// Masquer l'erreur
function hideError() {
    document.getElementById('error-message').classList.add('hidden');
}

// Afficher un message de succès
function showSuccess(message) {
    const errorDiv = document.getElementById('error-message');
    errorDiv.style.background = '#10b981';
    errorDiv.textContent = '✓ ' + message;
    errorDiv.classList.remove('hidden');
    
    // Réinitialiser après 3 secondes
    setTimeout(() => {
        errorDiv.classList.add('hidden');
        errorDiv.style.background = '#ef4444';
    }, 3000);
}