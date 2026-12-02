for (const table of document.querySelectorAll('[data-sort-table]')) {
    const headings = [...table.tHead.rows[0].cells];
    const body = table.tBodies[0];

    headings.forEach((heading, column) => {
        heading.querySelector('button').addEventListener('click', () => {
            const ascending = heading.getAttribute('aria-sort') !== 'ascending';
            const rows = [...body.rows].sort((first, second) => {
                const left = first.cells[column].dataset.value;
                const right = second.cells[column].dataset.value;
                if (left === '' || right === '') {
                    return Number(left === '') - Number(right === '');
                }
                const comparison = column === 0 ? left.localeCompare(right) : Number(left) - Number(right);

                return ascending ? comparison : -comparison;
            });

            body.append(...rows);
            for (const header of headings) {
                header.removeAttribute('aria-sort');
            }
            heading.setAttribute('aria-sort', ascending ? 'ascending' : 'descending');
        });
    });
}
