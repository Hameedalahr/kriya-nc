const fetchBtn = document.getElementById("fetchBtn");
const languageSelect = document.getElementById("language");
const keywordInput = document.getElementById("keyword");
const limitInput = document.getElementById("limit");
const newsContainer = document.getElementById("newsContainer");
const loader = document.getElementById("loader");

async function fetchNews() {
  newsContainer.innerHTML = "";
  loader.classList.remove("hidden");

  const checkboxes = document.querySelectorAll('input[type="checkbox"]:checked');
  const categories = Array.from(checkboxes).map(cb => cb.value);

  if (categories.length === 0) {
    alert("Please select at least one category!");
    loader.classList.add("hidden");
    return;
  }

  const lang = languageSelect.value;
  const keyword = keywordInput.value.trim();
  const limit = limitInput.value;

  const params = new URLSearchParams();
  params.append("lang", lang);
  params.append("max_results", limit);
  if (keyword) params.append("query", keyword);
  categories.forEach(cat => params.append("categories", cat));

  try {
    const res = await fetch(`http://127.0.0.1:8000/news?${params.toString()}`);
    if (!res.ok) throw new Error("Failed to fetch news");

    const data = await res.json();

    // Optional frontend duplicate removal
    const seen = new Set();
    const filteredNews = data.news.filter(article => {
      const key = (article.url || "") + (article.title || "") + (article.image || "");
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });

    renderNews(filteredNews);

  } catch (err) {
    console.error(err);
    newsContainer.innerHTML = `<p class="text-red-600 font-semibold text-center">Error fetching news. Try again later.</p>`;
  } finally {
    loader.classList.add("hidden");
  }
}

function renderNews(newsArray) {
  if (!newsArray || newsArray.length === 0) {
    newsContainer.innerHTML = `<p class="text-center text-gray-700 font-semibold">No news found.</p>`;
    return;
  }

  newsArray.forEach(article => {
    const card = document.createElement("div");
    card.className = "bg-white rounded-lg shadow p-4 flex flex-col";

    const img = document.createElement("img");
    img.src = article.image ?? `https://via.placeholder.com/400x200?text=${encodeURIComponent(article.title || "No Image")}`;
    img.alt = article.title || "News Image";
    img.className = "w-full h-48 object-cover rounded mb-4";
    card.appendChild(img);

    const title = document.createElement("h2");
    title.textContent = article.title || "No Title";
    title.className = "font-bold text-lg mb-2 text-blue-700";
    card.appendChild(title);

    const desc = document.createElement("p");
    desc.textContent = article.description || "No description available.";
    desc.className = "text-gray-700 flex-1 mb-2";
    card.appendChild(desc);

    const footer = document.createElement("div");
    footer.className = "flex justify-between items-center text-sm text-gray-500";
    const date = new Date(article.publishedAt);
    footer.innerHTML = `<span>${article.source?.name || article.source || "Unknown"}</span><span>${date.toLocaleString()}</span>`;
    card.appendChild(footer);

    const readMore = document.createElement("a");
    readMore.href = article.url;
    readMore.target = "_blank";
    readMore.textContent = "Read More";
    readMore.className = "mt-3 text-blue-600 hover:underline font-semibold";
    card.appendChild(readMore);

    newsContainer.appendChild(card);
  });
}

fetchBtn.addEventListener("click", fetchNews);
window.addEventListener("DOMContentLoaded", fetchNews);