const state = {
    user: null,
    token: localStorage.getItem('token'),
    currentPage: '/'
};

async function login(email, password) {
    const errorEl = document.getElementById('login-error');
    if (errorEl) errorEl.style.display = 'none';

    try {
        const data = await apis.login(email, password);

        if (data && data.status === 401) {
            if (errorEl) errorEl.style.display = 'block';
            return;
        }

        if (data) {
            state.token = data.access_token;
            localStorage.setItem('token', state.token);
            localStorage.setItem('isLoggedIn', 'true');
            await checkAuth();
            
            // Stage 5: 권한 값은 서버(DB)와 같은 대문자(PENDING/STAFF/ADMIN)로 비교합니다.
            if (state.user && state.user.role === 'PENDING') {
                navigate('/');
            } else {
                navigate('/patients');
            }
        }
    } catch (err) {
        if (errorEl) {
            errorEl.innerText = err.message || '로그인 중 오류가 발생했습니다.';
            errorEl.style.display = 'block';
        }
    }
}

async function logout(event) {
    if (event) event.preventDefault();
    try {
        if (typeof apis !== 'undefined' && apis.logout) {
            await apis.logout();
            state.token = null;
            state.user = null;
            localStorage.removeItem('token');
            localStorage.removeItem('isLoggedIn');
            updateNav();
            await navigate('/login');
        }
    } catch (err) {
        console.error('Logout failed:', err);
        // 에러가 발생하더라도 클라이언트 측 세션은 정리하고 로그인 페이지로 이동
        state.token = null;
        state.user = null;
        localStorage.removeItem('token');
        localStorage.removeItem('isLoggedIn');
        updateNav();
        navigate('/login');
    }
}

// =====================================================================
// [임시] 로그인 우회 — TODO(Stage5 로그인): 로그인 구현 시 제거
// 우리 백엔드에는 아직 로그인(/users/login)과 내 정보(/users/me) API가 없습니다.
// 그래서 서버의 회원 목록(GET /api/v1/users)에서 첫 번째 활성 회원을
// "임시 로그인 사용자"로 씁니다. 로그인을 구현하면 USE_TEMP_USER를 false로 바꾸고
// 아래 setTempUser 함수와 checkAuth 안의 임시 블록을 삭제합니다.
// =====================================================================
const USE_TEMP_USER = true;

async function setTempUser() {
    try {
        // skipAlert=true: 실패해도 알림창 대신 아래에서 직접 처리
        const users = await apis.request('/users', {}, true);
        if (!users || users.length === 0) {
            state.user = null;
            updateNav();
            utils.showAlert('DB에 회원이 없습니다. 회원가입을 먼저 하고 새로고침해 주세요.', 'info', '임시 로그인');
            return;
        }
        // 권한은 서버와 같은 대문자('PENDING', 'STAFF', 'ADMIN')로 비교합니다. (Stage 5에서 변경)
        // 새로 가입한 회원은 PENDING이라 화면이 막히므로, 임시 사용자는 'STAFF'로 고정합니다.
        state.user = { ...users[0], role: 'STAFF' };
        updateNav();
    } catch (err) {
        console.error('[임시 로그인] 회원 목록 조회 실패:', err);
    }
}

async function checkAuth() {
    // ----- [임시] 로그인 우회 시작 (TODO(Stage5 로그인): 로그인 구현 시 제거) -----
    if (USE_TEMP_USER) {
        await setTempUser();
        return;
    }
    // ----- [임시] 로그인 우회 끝 -----

    if (!state.token && localStorage.getItem('isLoggedIn') === 'true') {
        // 토큰은 없지만 로그인 상태 기록이 있으므로 리프레시 시도
        try {
            const refreshResponse = await apis.refresh();
            if (refreshResponse.ok) {
                const data = await refreshResponse.json();
                state.token = data.access_token;
                localStorage.setItem('token', state.token);
            } else {
                // 리프레시 실패 시 로그인 상태 해제
                localStorage.removeItem('isLoggedIn');
                return;
            }
        } catch (err) {
            return;
        }
    }
    
    if (!state.token) return;
    
    try {
        state.user = await apis.getMe();
        updateNav();
    } catch (err) {
        if (state.token) logout();
    }
}

function updateNav() {
    const authLink = document.getElementById('auth-link');
    const adminLinkContainer = document.getElementById('admin-link-container');
    
    if (state.user) {
        document.body.classList.add('logged-in');
        
        if (state.user.role === 'ADMIN') {
            adminLinkContainer.innerHTML = `<li><a href="/admin/users" onclick="route(event)" class="nav-btn">회원 관리</a></li>`;
        } else {
            adminLinkContainer.innerHTML = '';
        }
        
        authLink.innerHTML = `
            <span class="user-info" onclick="navigate('/my-page')" style="cursor: pointer;">${state.user.name}(${state.user.department})</span>
            <a href="#" onclick="logout(event)" class="nav-btn logout-btn">로그아웃</a>
        `;
    } else {
        document.body.classList.remove('logged-in');
        adminLinkContainer.innerHTML = '';
        authLink.innerHTML = `<a href="/login" onclick="route(event)" class="nav-btn login-btn">로그인</a>`;
    }
}

function route(event) {
    event.preventDefault();
    const path = event.target.getAttribute('href') || event.currentTarget.getAttribute('href');
    navigate(path);
}

async function navigate(path, pushState = true) {
    if (pushState) {
        window.history.pushState({}, "", path);
    }
    
    const url = new URL(window.location.origin + path);
    const pathname = url.pathname;
    const searchParams = Object.fromEntries(url.searchParams);
    
    state.currentPage = pathname;
    const app = document.getElementById('app');
    app.innerHTML = '<div class="card">로딩 중...</div>';

    try {
        // 권한 체크
        const publicPaths = ['/', '/home', '/login', '/signup'];
        if (!state.user && !publicPaths.includes(pathname)) {
            await navigate('/login');
            return;
        }

        // Stage 5 ②: 승인 대기(PENDING) 회원도 마이페이지는 사용할 수 있다
        // (REQ-USER-009 "모든 로그인 유저는 마이페이지에서 회원탈퇴", REQ-USER-006 마이페이지 조회)
        const pendingAllowedPaths = [...publicPaths, '/my-page'];
        if (state.user && state.user.role === 'PENDING' && !pendingAllowedPaths.includes(pathname)) {
            utils.showAlert('승인 대기 중인 사용자입니다. 관리자의 승인 이후에 사용가능합니다.', 'error', '접근 제한');
            await navigate('/');
            return;
        }

        if (pathname === '/admin/users' && state.user?.role !== 'ADMIN') {
            utils.showAlert('관리자 권한이 필요합니다.', 'error', '접근 제한');
            await navigate('/');
            return;
        }

        if (pathname === '/' || pathname === '/home') {
            await pages.renderHome();
        } else if (pathname === '/login') {
            await pages.renderLogin();
        } else if (pathname === '/signup') {
            await pages.renderSignup();
        } else if (pathname === '/patients') {
            await pages.renderPatients(searchParams);
        } else if (pathname === '/patients/create') {
            await pages.renderPatientCreate();
        } else if (pathname.startsWith('/patients/') && pathname.endsWith('/medical-records/create')) {
            const patientId = pathname.split('/')[2];
            await pages.renderRecordCreate(patientId);
        } else if (pathname === '/my-page') {
            pages.renderMyPage();
        } else if (pathname === '/admin/users') {
            await pages.renderAdminUsers(searchParams);
        } else if (pathname.startsWith('/patients/')) {
            const patientId = pathname.split('/')[2];
            await pages.renderPatientDetail(patientId);
        } else if (pathname.startsWith('/medical-records/')) {
            const recordId = pathname.split('/')[2];
            await pages.renderRecordDetail(recordId);
        } else {
            app.innerHTML = '<div class="card"><h2>404</h2><p>페이지를 찾을 수 없습니다.</p></div>';
        }
    } catch (err) {
        app.innerHTML = `<div class="card"><h2>오류</h2><p>${err.message}</p><button onclick="navigate('/')">홈으로</button></div>`;
    }
}

window.onpopstate = () => {
    navigate(window.location.pathname + window.location.search, false);
};

document.addEventListener('DOMContentLoaded', () => {
    checkAuth().then(() => {
        navigate(window.location.pathname + window.location.search, false);
    });
});
