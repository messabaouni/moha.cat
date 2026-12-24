// Converteix cada imatge Markdown (que sigui l'únic contingut d'un paràgraf)
// en <figure> amb el text alternatiu com a peu de foto.
function transform(node) {
  if (!node.children) return;
  node.children = node.children.map((child) => {
    if (child.type === 'element' && child.tagName === 'p') {
      const kids = child.children.filter((c) => !(c.type === 'text' && !c.value.trim()));
      const img = kids[0];
      const alt = img?.properties?.alt?.toString().trim();
      if (kids.length === 1 && img.type === 'element' && img.tagName === 'img' && alt) {
        return {
          type: 'element',
          tagName: 'figure',
          properties: { className: ['cover'] },
          children: [img, { type: 'element', tagName: 'figcaption', properties: {}, children: [{ type: 'text', value: alt }] }],
        };
      }
    }
    transform(child);
    return child;
  });
}

export default function rehypeFigure() {
  return (tree) => transform(tree);
}
