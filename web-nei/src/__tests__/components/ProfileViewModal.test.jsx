import React from 'react';
import { describe, test, expect, vi } from 'vitest';
import { render, screen, fireEvent, within } from '@testing-library/react';

vi.mock('../../hooks/useFamilyData', () => ({
    useCourses: () => ({ courses: [], loading: false, error: null }),
}));
vi.mock('../../components/MaterialSymbol', () => ({
    default: ({ icon, className }) => (
        <span className={className} data-testid={`icon-${icon}`}>{icon}</span>
    ),
}));
vi.mock('framer-motion', () => ({
    motion: {
        div: ({ children, className, onClick }) => (
            <div className={className} onClick={onClick}>{children}</div>
        ),
        ul: ({ children, className }) => <ul className={className}>{children}</ul>,
    },
    AnimatePresence: ({ children }) => <>{children}</>,
}));
vi.mock('../../components/Modal', () => ({
    useBodyScrollLock: () => {},
}));
vi.mock('../../components/Avatar', () => ({
    default: () => <div data-testid="avatar" />,
}));
vi.mock('../../components/Family/index', () => ({
    ChildrenList: () => <div data-testid="children-list" />,
}));

import ProfileViewModal from '../../components/Family/Modals/ProfileViewModal';

const role = (name, parent, roleName, year) => ({
    name,
    parent_org_name: parent,
    role_id: `${name}.${parent}.${roleName}`,
    role_name: roleName,
    year,
    year_display_format: 'academic',
    hidden: false,
    icon: null,
});

const user = {
    id: 1,
    name: 'Exemplo da Silva',
    start_year: 20,
    organizations: [
        role('AETTUA', 'Mesa da Assembleia', 'Segundo Secretário', 22),
        role('AETTUA', 'Direção', 'Secretário', 21),
        role('AETTUA', 'Mesa da Assembleia', 'Segundo Secretário', 23),
        role('CF', 'Faina Académica', 'Comissão de Faina', 24),
        { ...role('NEI', null, 'Escondido', 24), hidden: true },
    ],
};

const renderModal = (overrides = {}) =>
    render(
        <ProfileViewModal
            isOpen
            user={user}
            allUsers={[]}
            onClose={() => {}}
            {...overrides}
        />
    );

describe('ProfileViewModal insignias', () => {
    test('names each organization once with its bodies below', () => {
        // Arrange / Act
        renderModal();

        // Assert
        expect(screen.getAllByText('AETTUA')).toHaveLength(1);
        expect(screen.getByText('Direção')).toBeInTheDocument();
        expect(screen.getByText('Mesa da Assembleia')).toBeInTheDocument();
    });

    test('keeps roles of different bodies in their own group', () => {
        // Arrange / Act
        const { container } = renderModal();

        // Assert: the Direção heading is followed by the Secretário row, not by
        // a role of another body.
        const direcao = screen.getByText('Direção').parentElement;
        expect(within(direcao).getByText('Secretário')).toBeInTheDocument();
        expect(within(direcao).queryByText('Segundo Secretário')).not.toBeInTheDocument();
        expect(container).toBeTruthy();
    });

    test('orders faina organizations before the student unions', () => {
        // Arrange / Act
        renderModal();

        // Assert
        const headings = screen.getAllByText(/^(CF|AETTUA)$/).map(node => node.textContent);
        expect(headings).toEqual(['CF', 'AETTUA']);
    });

    test('collapses repeated mandates into one expandable row', () => {
        // Arrange / Act
        renderModal();

        // Assert
        expect(screen.getByText('22/23 – 23/24')).toBeInTheDocument();
        expect(screen.getByText('2 mandatos')).toBeInTheDocument();
    });

    test('expands a row into its individual years on click', () => {
        // Arrange
        renderModal();

        // Act
        fireEvent.click(screen.getByText('Segundo Secretário').closest('button'));

        // Assert
        expect(screen.getByText('23/24')).toBeInTheDocument();
        expect(screen.getByText('22/23')).toBeInTheDocument();
    });

    test('leaves hidden roles out, count included', () => {
        // Arrange / Act
        renderModal();

        // Assert
        expect(screen.queryByText('Escondido')).not.toBeInTheDocument();
        expect(screen.getByText('4')).toBeInTheDocument();
    });

    test('renders nothing without a user', () => {
        // Arrange / Act
        const { container } = renderModal({ user: null });

        // Assert
        expect(container).toBeEmptyDOMElement();
        expect(screen.queryByText('Insígnias')).not.toBeInTheDocument();
    });

    it.each([[true, 1], [false, 0], [undefined, 0]])('shows the heart border when highlighted is %s', (highlighted, count) => {
        const { container } = renderModal({ user: { ...user, highlighted } });

        const hearts = [...container.ownerDocument.querySelectorAll('div')]
            .filter((div) => div.style.width === '130%');
        expect(hearts).toHaveLength(count);
    });
});
