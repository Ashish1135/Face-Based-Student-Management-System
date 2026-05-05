function checkSession() {
  return true;
}

async function logout() {
  if (!confirm('Are you sure you want to logout?')) return;

  try {
    await fetch('/api/students/logout', {
      method: 'POST',
      credentials: 'same-origin'
    });
  } catch (error) {
    console.error('Logout failed:', error);
  }

  localStorage.clear();
  window.location.href = '/';
}

let currentCalendarDate = new Date();
let dashboardCalendarEvents = [];

function calendarEscape(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function eventsForDate(dateKey) {
  return (dashboardCalendarEvents || []).filter(event => event.date === dateKey);
}

function renderCalendar(events) {
  if (Array.isArray(events)) {
    dashboardCalendarEvents = events;
  } else if (window.dashboardData?.calendar_events) {
    dashboardCalendarEvents = window.dashboardData.calendar_events;
  }

  const monthDisplay = document.getElementById('currentMonth');
  const calendarGrid = document.getElementById('calendarGrid');
  if (!monthDisplay || !calendarGrid) return;

  const year = currentCalendarDate.getFullYear();
  const month = currentCalendarDate.getMonth();
  const firstDay = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const today = new Date();

  monthDisplay.textContent = new Date(year, month).toLocaleDateString('en-US', {
    month: 'long',
    year: 'numeric'
  });

  const dayHeaders = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  let html = dayHeaders.map(day => `<div class="calendar-day-header">${day}</div>`).join('');

  for (let index = 0; index < firstDay; index += 1) {
    html += '<div class="calendar-day other-month"></div>';
  }

  for (let day = 1; day <= daysInMonth; day += 1) {
    const dateKey = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
    const dayEvents = eventsForDate(dateKey);
    const isToday =
      today.getDate() === day &&
      today.getMonth() === month &&
      today.getFullYear() === year;
    html += `
      <div class="calendar-day ${isToday ? 'today' : ''} ${dayEvents.length ? 'has-events' : ''}" onclick="showDayEvents('${dateKey}')">
        <div class="day-number">${day}</div>
        ${dayEvents.slice(0, 2).map(event => `
          <div class="calendar-event event-${calendarEscape(event.type || 'lecture')}" title="${calendarEscape(event.title || '')}">
            ${calendarEscape(event.short_title || event.label || event.title || 'Event')}
          </div>
        `).join('')}
        ${dayEvents.length > 2 ? `<div class="calendar-more">+${dayEvents.length - 2}</div>` : ''}
      </div>
    `;
  }

  calendarGrid.innerHTML = html;
}

function prevMonth() {
  currentCalendarDate.setMonth(currentCalendarDate.getMonth() - 1);
  renderCalendar();
}

function nextMonth() {
  currentCalendarDate.setMonth(currentCalendarDate.getMonth() + 1);
  renderCalendar();
}

function showDayEvents(dateKey) {
  if (typeof showToast === 'function') {
    const events = eventsForDate(dateKey);
    if (!events.length) {
      showToast('No academic items on this date.', 'fas fa-calendar');
      return;
    }
    const first = events[0];
    const extra = events.length > 1 ? ` +${events.length - 1} more` : '';
    showToast(`${first.label || 'Event'}: ${first.title || first.short_title}${extra}`, 'fas fa-calendar');
  }
}

function renderNotifications() {
  if (typeof renderDashboardNotifications === 'function' && window.dashboardData) {
    renderDashboardNotifications(window.dashboardData);
    return;
  }

  const container = document.getElementById('notifDropdown');
  if (!container) return;
  container.innerHTML = `
    <div class="notif-header">
      <span>Notifications</span>
      <span class="notif-count">No new</span>
    </div>
    <div style="padding:16px;color:var(--text-muted);font-size:13px;text-align:center">
      Loading notifications...
    </div>
  `;
}

function markAllRead() {
  if (typeof markDashboardNotificationsRead === 'function') {
    markDashboardNotificationsRead();
  }
}

function initializeUIImprovements() {
  if (!checkSession()) return;
  renderCalendar();
  renderNotifications();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initializeUIImprovements);
} else {
  initializeUIImprovements();
}

window.checkSession = checkSession;
window.logout = logout;
window.prevMonth = prevMonth;
window.nextMonth = nextMonth;
window.showDayEvents = showDayEvents;
window.markAllRead = markAllRead;
