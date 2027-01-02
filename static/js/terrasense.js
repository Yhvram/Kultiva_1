const pilot = document.getElementById("pilot-request");
pilot.onsubmit = async event => {
  event.preventDefault();
  const button = pilot.querySelector("button"), status = pilot.querySelector("[role=status]");
  button.disabled = true;
  try {
    const response = await fetch("/api/v1/terrasense/proposals", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify(Object.fromEntries(new FormData(pilot)))
    });
    if (!response.ok) throw Error();
    const result = await response.json();
    pilot.reset();
    status.textContent = "Proposal request received. Your reference is #" + result.id + ".";
  } catch {
    status.textContent = "Your request could not be confirmed. Please try again.";
  } finally { button.disabled = false; }
};

const video = document.getElementById("pilot-video");
const chapters = document.querySelectorAll(".pilot-chapters button");
function highlightChapter() {
  for (const chapter of chapters) {
    const start = Number(chapter.dataset.time);
    chapter.setAttribute("aria-pressed", String(video.currentTime >= start && video.currentTime < start + 8));
  }
}
for (const chapter of chapters) {
  chapter.onclick = () => {
    video.currentTime = Number(chapter.dataset.time);
    video.play().catch(() => {});
  };
}
video.addEventListener("timeupdate", highlightChapter);
highlightChapter();
