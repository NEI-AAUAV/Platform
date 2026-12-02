import React from 'react';
import { describe, test, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';

vi.mock('../../components/MaterialSymbol', () => ({
    default: ({ icon, className }) => (
        <span className={className} data-testid={`icon-${icon}`}>{icon}</span>
    ),
}));
vi.mock('framer-motion', () => ({
    motion: {
        ul: ({ children, className }) => <ul className={className}>{children}</ul>,
    },
    AnimatePresence: ({ children }) => <>{children}</>,
}));

import InsigniaRow from '../../components/Family/Modals/InsigniaRow';

const entry = (overrides) => ({
    roleKey: '.3.33.42.',
    roleName: 'Segundo Secretário',
    icon: null,
    format: 'academic',
    years: [23, 22],
    mandates: 2,
    ...overrides,
});

describe('InsigniaRow', () => {
    const onToggle = vi.fn();

    beforeEach(() => {
        onToggle.mockClear();
    });

    test('renders a single mandate as an inert row', () => {
        // Arrange
        const single = entry({ years: [21], mandates: 1, roleName: 'Secretário' });

        // Act
        render(<InsigniaRow entry={single} isExpanded={false} onToggle={onToggle} />);

        // Assert
        expect(screen.getByText('Secretário')).toBeInTheDocument();
        expect(screen.getByText('21/22')).toBeInTheDocument();
        expect(screen.queryByRole('button')).not.toBeInTheDocument();
    });

    test('renders repeated mandates as a button with the year range and count', () => {
        // Arrange / Act
        render(<InsigniaRow entry={entry()} isExpanded={false} onToggle={onToggle} />);

        // Assert
        const button = screen.getByRole('button');
        expect(button).toHaveAttribute('aria-expanded', 'false');
        expect(screen.getByText('22/23 – 23/24')).toBeInTheDocument();
        expect(screen.getByText('2 mandatos')).toBeInTheDocument();
    });

    test('calls onToggle with the role key when clicked', () => {
        // Arrange
        render(<InsigniaRow entry={entry()} isExpanded={false} onToggle={onToggle} />);

        // Act
        fireEvent.click(screen.getByRole('button'));

        // Assert
        expect(onToggle).toHaveBeenCalledWith('.3.33.42.');
    });

    test('lists the individual years while expanded', () => {
        // Arrange / Act
        render(<InsigniaRow entry={entry()} isExpanded onToggle={onToggle} />);

        // Assert
        expect(screen.getByRole('button')).toHaveAttribute('aria-expanded', 'true');
        expect(screen.getByText('23/24')).toBeInTheDocument();
        expect(screen.getByText('22/23')).toBeInTheDocument();
    });

    test('hides the individual years while collapsed', () => {
        // Arrange / Act
        render(<InsigniaRow entry={entry()} isExpanded={false} onToggle={onToggle} />);

        // Assert
        expect(screen.queryByText('23/24')).not.toBeInTheDocument();
    });

    test('shows the backend icon when there is one', () => {
        // Arrange / Act
        const { container } = render(
            <InsigniaRow entry={entry({ icon: '/anzol.svg' })} isExpanded={false} onToggle={onToggle} />
        );

        // Assert
        expect(container.querySelector('img')).toHaveAttribute('src', '/anzol.svg');
        expect(screen.queryByTestId('icon-badge')).not.toBeInTheDocument();
    });

    test('falls back to the badge symbol without an icon', () => {
        // Arrange / Act
        render(<InsigniaRow entry={entry()} isExpanded={false} onToggle={onToggle} />);

        // Assert
        expect(screen.getByTestId('icon-badge')).toBeInTheDocument();
    });
});
