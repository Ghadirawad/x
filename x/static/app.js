// ##############################
// NAV / BURGER TOGGLE
// ##############################
const burger = document.querySelector(".burger");
const nav = document.querySelector("nav");

// ##############################
async function server(url, method, data_source_selector, function_after_fetch){
  let conn = null
  if( method.toUpperCase() == "POST" ){
    const data_source = document.querySelector(data_source_selector)
    conn = await fetch(url, {
      method: method,
      body: new FormData(data_source)
    })    
  }
  const data_from_server = await conn.text()
  if( ! conn){ console.log("error connecting to the server") }
  window[function_after_fetch](data_from_server)
}


async function toggleFollow(target_user_pk, btnEl) {
  try {
    const res = await fetch(`/api-toggle-follow/${target_user_pk}`, {
      method: "POST",
    });

    if (!res.ok) {
      const errorText = await res.text();
      console.error("Follow error:", errorText);
      alert("Could not update follow status.");
      return;
    }

    const data = await res.json();
    const isFollowing = data.is_following;

    if (btnEl) {
      btnEl.textContent = isFollowing ? "Following" : "Follow";
      btnEl.classList.toggle("following", isFollowing);
    }
  } catch (error) {
    console.error("toggleFollow error:", error);
    alert("Something went wrong with follow/unfollow.");
  }
}


// ##############################
function get_search_results(url, method, data_source_selector, function_after_fetch){
  const txt_search_for = document.querySelector("#txt_search_for")
  if( txt_search_for.value == ""  ){ 
    console.log("empty search"); 
    document.querySelector("#search_results").innerHTML = ""
    document.querySelector("#search_results").classList.add("d-none")
    return false 
  }
  server(url, method, data_source_selector, function_after_fetch)
}
// ##############################
function parse_search_results(data_from_server){
  // console.log(data_from_server)
  data_from_server = JSON.parse(data_from_server)
  let users = ""
  data_from_server.forEach( (user) => {
    let user_avatar_path = user.user_avatar_path || "/static/images/unknown.jpg"
    let html = `
    <div class="d-flex a-items-center">
      <img src="${user_avatar_path}" class="w-8 h-8 rounded-full" alt="Profile Picture">
      <div class="w-full ml-2">
            <p class="">
                ${user.user_first_name} ${user.user_last_name}
                <span class="text-c-gray:+20 text-70">@${user.user_username}</span>
            </p>                
        </div>
        <button class="follow-btn" onclick="toggleFollow('${user.user_pk}', this)">Follow</button>
    </div>`;
    users += html
  })
  console.log(users)
  document.querySelector("#search_results").innerHTML = users
  document.querySelector("#search_results").classList.remove("d-none")
}




// ##############################
burger.addEventListener("click", () => {
  // toggle nav
  nav.classList.toggle("active");

  // toggle icon
  burger.classList.toggle("open");
});

// ######################
function startEditPost(post_pk) {
  const textEl = document.querySelector(`#post_text_${post_pk}`);
  const formEl = document.querySelector(`#edit_form_${post_pk}`);
  if (!textEl || !formEl) return;

  const textarea = document.querySelector(`#edit_text_${post_pk}`);
  if (textarea) {
    textarea.value = (textEl.dataset.message || textEl.innerText || "").trim();
  }

  textEl.classList.add("d-none");
  formEl.classList.remove("d-none");
}

function cancelEditPost(post_pk) {
  const textEl = document.querySelector(`#post_text_${post_pk}`);
  const formEl = document.querySelector(`#edit_form_${post_pk}`);
  if (!textEl || !formEl) return;

  formEl.classList.add("d-none");
  textEl.classList.remove("d-none");
}

async function submitEditPost(post_pk) {
  try {
    const textEl = document.querySelector(`#post_text_${post_pk}`);
    const formEl = document.querySelector(`#edit_form_${post_pk}`);
    const textarea = document.querySelector(`#edit_text_${post_pk}`);
    if (!textEl || !formEl || !textarea) return;

    const newMessage = textarea.value;

    const formData = new FormData();
    formData.append("post_message", newMessage);

    const res = await fetch(`/api-update-post/${post_pk}`, {
      method: "POST",
      body: formData,
    });

    if (!res.ok) {
      const errorText = await res.text();
      console.error("Update error:", errorText);
      alert("Could not update the post.");
      return;
    }

    const data = await res.json();

    // Update text in the DOM
    textEl.innerText = data.post_message;
    textEl.dataset.message = data.post_message;

    // Hide editor, show text
    formEl.classList.add("d-none");
    textEl.classList.remove("d-none");
  } catch (error) {
    console.error("Edit post error:", error);
    alert("Something went wrong updating the post.");
  }
}

async function deletePost(post_pk) {
  try {
    const confirmDelete = confirm("Are you sure you want to delete this post?");
    if (!confirmDelete) return;

    const res = await fetch(`/api-delete-post/${post_pk}`, {
      method: "DELETE",
    });

    if (!res.ok) {
      const errorText = await res.text();
      console.error("Delete error:", errorText);
      alert("Could not delete the post.");
      return;
    }

    const article = document.querySelector(`#post_${post_pk}`);
    if (article) {
      article.remove();
    }
  } catch (error) {
    console.error("Delete post error:", error);
    alert("Something went wrong deleting the post.");
  }
}

async function toggleComments(post_pk) {
  try {
    const container = document.querySelector(`#comments_${post_pk}`);
    if (!container) return;

    const isHidden = container.classList.contains("d-none");

    // First time we open → load from server
    if (isHidden && !container.dataset.loaded) {
      const res = await fetch(`/api-get-comments/${post_pk}`);
      if (!res.ok) {
        const errorText = await res.text();
        console.error("Get comments error:", errorText);
        return;
      }
      const html = await res.text();
      container.innerHTML = html;
      container.dataset.loaded = "1";
    }

    container.classList.toggle("d-none");
  } catch (error) {
    console.error("Toggle comments error:", error);
  }
}

async function submitComment(post_pk) {
  try {
    const textarea = document.querySelector(`#comment_input_${post_pk}`);
    if (!textarea) return;

    const message = textarea.value.trim();
    if (!message) return;

    const formData = new FormData();
    formData.append("comment_message", message);

    const res = await fetch(`/api-create-comment/${post_pk}`, {
      method: "POST",
      body: formData,
    });

    if (!res.ok) {
      const errorText = await res.text();
      console.error("Create comment error:", errorText);
      alert("Could not post comment.");
      return;
    }

    const html = await res.text();

    const list = document.querySelector(`#comments_list_${post_pk}`);
    if (list) {
      list.insertAdjacentHTML("beforeend", html);
    }

    textarea.value = "";

    // Update comment counter on the post
    const counterEl = document.querySelector(`#comments_count_${post_pk}`);
    if (counterEl) {
      const current = parseInt(counterEl.textContent || "0", 10);
      counterEl.textContent = current + 1;
    }
  } catch (error) {
    console.error("Submit comment error:", error);
    alert("Something went wrong posting the comment.");
  }
}
