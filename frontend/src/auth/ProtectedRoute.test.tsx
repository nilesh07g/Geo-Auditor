import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { ProtectedRoute } from './ProtectedRoute';

const authState = vi.hoisted(() => ({
  session: null as { access_token: string } | null,
  isLoading: false,
}));

vi.mock('./useAuth', () => ({
  useAuth: () => authState,
}));

function renderProtectedRoute() {
  return render(
    <MemoryRouter initialEntries={['/history']}>
      <Routes>
        <Route path="/login" element={<h1>Sign in</h1>} />
        <Route element={<ProtectedRoute />}>
          <Route path="/history" element={<h1>Audit history</h1>} />
        </Route>
      </Routes>
    </MemoryRouter>
  );
}

describe('ProtectedRoute', () => {
  it('shows session restoration while authentication is loading', () => {
    authState.isLoading = true;
    authState.session = null;

    renderProtectedRoute();

    expect(screen.getByRole('status')).toHaveTextContent('Restoring your session');
  });

  it('redirects a signed-out visitor to sign in', () => {
    authState.isLoading = false;
    authState.session = null;

    renderProtectedRoute();

    expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Audit history' })).not.toBeInTheDocument();
  });

  it('renders the protected page for a signed-in visitor', () => {
    authState.isLoading = false;
    authState.session = { access_token: 'access-token' };

    renderProtectedRoute();

    expect(screen.getByRole('heading', { name: 'Audit history' })).toBeInTheDocument();
  });
});
