const detail = document.getElementById("listingDetail");
const itemId = detail.dataset.itemId;

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

async function loadListing() {
    try {
        const listing = await window.ksuSession.api(`/listings/${itemId}`);
        renderListing(listing);
    } catch (error) {
        detail.textContent = error.message;
    }
}

function renderListing(listing) {
    detail.replaceChildren();
    detail.className = "listing-detail";

    const imageWrap = el("div", "listing-detail__image");
    if (listing.Image_URL) {
        const image = el("img");
        image.src = listing.Image_URL;
        image.alt = listing.Item_Name || "Listing image";
        imageWrap.append(image);
    } else {
        imageWrap.append(el("span", "", "📦"));
    }

    const info = el("section", "listing-detail__info");
    info.append(
        el("span", "listing-card__category", listing.Item_Type || "Other"),
        el("h1", "", listing.Item_Name || "Untitled listing"),
        el("p", "listing-detail__price", `$${Number(listing.Item_Price || 0).toFixed(2)}`),
        el("p", "", listing.Item_Description || "")
    );

    const actions = el("div", "listing-detail__actions");
    const messageButton = el("button", "button button--primary", "Message seller");
    messageButton.type = "button";
    messageButton.addEventListener("click", () => startConversation(listing));
    actions.append(messageButton);

    if (window.ksuSession.get() && window.ksuSession.get() === String(listing.Seller_ID || "")) {
        const deleteButton = el("button", "button button--danger", "Delete listing");
        deleteButton.type = "button";
        deleteButton.addEventListener("click", deleteListing);
        actions.append(deleteButton);
    }
    info.append(actions);

    const comments = el("section", "listing-comments");
    comments.append(el("h2", "", "Comments"));
    const commentList = el("div", "listing-comments__list");
    const form = el("form", "listing-comments__form");
    form.innerHTML = `<label for="commentText">Add a comment</label><textarea id="commentText" maxlength="500" required></textarea><button type="submit" class="button button--primary">Post comment</button>`;
    form.addEventListener("submit", (event) => addComment(event, commentList));
    comments.append(commentList, form);

    detail.append(imageWrap, info, comments);
    loadComments(commentList);
}

async function startConversation() {
    const userId = await window.ksuSession.ensure();
    if (!userId) return;
    try {
        const conversation = await window.ksuSession.api("/conversations", {
            json: { user_id: userId, item_id: Number(itemId) }
        });
        window.location.href = `/messages?conversation=${conversation.Conversation_ID}`;
    } catch (error) {
        alert(error.message);
    }
}

async function deleteListing() {
    const userId = window.ksuSession.get();
    if (!userId || !confirm("Delete this listing?")) return;
    try {
        await window.ksuSession.api(`/listings/${itemId}?user_id=${encodeURIComponent(userId)}`, { method: "DELETE" });
        window.location.href = "/";
    } catch (error) {
        alert(error.message);
    }
}

async function loadComments(list) {
    try {
        const comments = await window.ksuSession.api(`/listings/${itemId}/comments`);
        list.replaceChildren();
        if (!comments.length) {
            list.append(el("p", "listing-comments__empty", "No comments yet."));
            return;
        }
        for (const comment of comments) {
            const row = el("article", "listing-comment");
            row.append(el("strong", "", comment.Author_ID), el("p", "", comment.Comment_Text));
            list.append(row);
        }
    } catch (error) {
        list.textContent = error.message;
    }
}

async function addComment(event, list) {
    event.preventDefault();
    const userId = await window.ksuSession.ensure();
    if (!userId) return;
    const textarea = event.currentTarget.querySelector("textarea");
    try {
        await window.ksuSession.api(`/listings/${itemId}/comments`, {
            json: { user_id: userId, text: textarea.value }
        });
        textarea.value = "";
        await loadComments(list);
    } catch (error) {
        alert(error.message);
    }
}

loadListing();
