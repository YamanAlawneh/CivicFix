const department=document.querySelector('#dept')
const team=document.querySelector('#team')
function listCrews(){
    const ids=department.selectedOptions[0].dataset.crews.split(',')
    const previous=team.value
    team.replaceChildren(...ids.map(id=>new Option(team.dataset.prefix+' '+id,id)))
    if(ids.includes(previous)) team.value=previous
}
department.addEventListener('change',listCrews)
window.addEventListener('pageshow',listCrews)
