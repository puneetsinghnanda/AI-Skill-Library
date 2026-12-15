// Fonts (redesign spec §2.2): self-hosted by @fontsource (CSP font-src 'self'), font-display: swap.
import '@fontsource/montserrat/600.css';
import '@fontsource/montserrat/700.css';
import '@fontsource/montserrat/800.css';
import '@fontsource/inter/400.css';
import '@fontsource/inter/500.css';
import '@fontsource/inter/600.css';
import '@fontsource/jetbrains-mono/500.css';
import './theme/tokens.css';
import './theme/base.css';
import './theme/v2.css';
import './theme/marketing.css';
import './theme/marketing-pages.css';
import './theme/marketing-home.css';
import './theme/pods.css';
import './theme/print.css';

const root = document.getElementById('root');
if (!root) throw new Error('#root is missing');

// `import.meta.env.MODE` is replaced at build time, so a production build drops the demo branch
// entirely; scripts/check-bundle.mjs verifies that (TC-POR-010).
if (import.meta.env.MODE === 'demo') {
  void import('./demo/startDemo').then((m) => m.startDemo(root));
} else {
  void import('./auth/startProd').then((m) => m.startProd(root));
}
