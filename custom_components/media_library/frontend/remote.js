const gap = (from, to) => Math.max(0, to.left - from.right, from.left - to.right);
const middle = box => (box.left + box.right) / 2;
const closest = (from, boxes) => boxes.sort((a, b) => gap(from, a) - gap(from, b) || Math.abs(middle(a) - middle(from)) - Math.abs(middle(b) - middle(from)))[0];

/** The box an arrow key leads to: sideways within the same line, up and down to the nearest line. */
export function nextBox(key, from, boxes) {
  const others = boxes.filter(box => box !== from);
  if (key === 'ArrowLeft' || key === 'ArrowRight') {
    const side = key === 'ArrowLeft' ? -1 : 1;
    return closest(from, others.filter(box => box.top < from.bottom && box.bottom > from.top && (middle(box) - middle(from)) * side > 0));
  }
  if (key === 'ArrowDown') {
    const below = others.filter(box => box.top >= from.bottom - 4);
    const line = below.reduce((a, b) => (b.top < a.top ? b : a), below[0]);
    return closest(from, below.filter(box => box.top < (line.top + line.bottom) / 2));
  }
  const above = others.filter(box => box.bottom <= from.top + 4);
  const line = above.reduce((a, b) => (b.bottom > a.bottom ? b : a), above[0]);
  return closest(from, above.filter(box => box.bottom > (line.top + line.bottom) / 2));
}
