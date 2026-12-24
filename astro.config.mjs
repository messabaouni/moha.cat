import { defineConfig } from 'astro/config';
import rehypeFigure from './src/lib/rehype-figure.mjs';

export default defineConfig({
  site: 'https://moha.cat',
  markdown: { rehypePlugins: [rehypeFigure] },
});
