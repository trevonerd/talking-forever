-- This visible badge describes the currently focused native draft. Its changing
-- identifier stays local to this UI session and contains no recipient or text.
local _, TF = ...
local current, lastKind, lastTarget, lastText, prepared, preparedText
local uninterrupted = false
local reset, openedRoute
local observed = setmetatable({}, {__mode="k"})
local function interrupt(box)
    if current == box then
        uninterrupted, prepared, preparedText = false,nil,nil
    end
end
local function observe(box)
    if observed[box] then return end
    observed[box] = true
    local function closed(self)
        if current == self then reset() end
    end
    box:HookScript("OnHide", closed)
    if hooksecurefunc and box.ClearChat then hooksecurefunc(box,"ClearChat",closed) end
    box:HookScript("OnMouseDown", interrupt)
    box:HookScript("OnKeyUp",function(self,key)
        if key=="END" and current==self and self:HasFocus() and not InCombatLockdown()
            and not IsShiftKeyDown() and not IsControlKeyDown() and not IsAltKeyDown() then
            local text=self:GetText()
            if (not issecretvalue or not issecretvalue(text)) and self:GetCursorPosition()==#text then
                self:HighlightText(0,0)
                TF.prepareAppend(self)
            end
        end
    end)
    box:HookScript("OnKeyDown",function(self,key)
        if (IsControlKeyDown() and key=="A") or key=="LEFT" or key=="RIGHT" or
           key=="HOME" or key=="END" or key=="UP" or key=="DOWN" then interrupt(self) end
    end)
end
local serial = math.random(1, 16777214)
local destinations, nextDestination = {}, math.random(1, 16777214)
local destination, fingerprint
local revision = 0
reset = function()
    openedRoute=nil
    uninterrupted = false
    current, lastKind, lastTarget, lastText, prepared, preparedText = nil,nil,nil,nil,nil,nil
end
function TF.prepareAppend(box)
    prepared, preparedText = box, box:GetText()
end

function TF.draftStatus()
    local box = ChatFrameUtil.GetActiveWindow() or current
    if not TF.db or not TF.db.enabled or not box or not box:IsVisible()
       or InCombatLockdown() then
        reset()
        return
    end
    local password,secure,ime=box:IsPassword(),box:IsSecureText(),box:IsInIMECompositionMode()
    if (issecretvalue and (issecretvalue(password) or issecretvalue(secure) or issecretvalue(ime))) or
       password or secure or ime then
        reset()
        return
    end
    local route = TF.context(box)
    if not route or not TF.available(route) then reset(); return end
    local text = box:GetText()
    if (issecretvalue and issecretvalue(text)) or text:match("^%s*/") then reset(); return end
    if current ~= box or lastKind ~= route.kind or lastTarget ~= route.target then
        if not box:HasFocus() then reset(); return end
        if current then prepared,preparedText=nil,nil end
        serial = serial % 16777215 + 1
        revision = 0
        current, lastKind, lastTarget = box, route.kind, route.target
        local key = route.kind .. ":" .. tostring(route.target or "")
        if not destinations[key] then
            nextDestination = nextDestination % 16777215 + 1
            destinations[key] = nextDestination
        end
        destination = destinations[key]
        uninterrupted = false
        observe(box)
    end
    if text ~= lastText then
        revision = (revision + 1) % 256
        lastText = text
        fingerprint = 0
        for i=1,#text do fingerprint = (fingerprint*31 + text:byte(i)) % 65521 end
    end
    if preparedText ~= text then prepared, preparedText = nil,nil end
    if #text>255 then reset(); return end
    if not box:HasFocus() then
        return serial,revision,#text,0,8,destination,fingerprint
    end
    -- Ctrl+Space can leave a space in the focused chat. Its bytes still count
    -- toward the native limit and the companion's insertion confirmation.
    local blank = not text:find("%S")
    local atEnd = box:GetCursorPosition() == #text
    if blank or prepared == box then uninterrupted = true end
    if not atEnd then
        interrupt(box)
    end
    local bytes = #text
    local maxBytes, maxLetters = box:GetMaxBytes(), box:GetMaxLetters()
    local room = 255 - bytes
    if maxBytes > 0 then room = math.min(room, maxBytes-bytes) end
    if maxLetters > 0 then room = math.min(room, maxLetters-box:GetNumLetters()) end
    local flags = (blank or prepared == box) and 1 or 0
    if not blank and uninterrupted then flags = flags + 4 end
    if text ~= "" and not text:match("%s$") then flags = flags + 2 end
    if serial==openedRoute then flags=flags+16 end
    return serial,revision,bytes,math.max(0,room),flags,destination,fingerprint
end

function TF.markOpened()
    openedRoute=TF.draftStatus()
end

function TF.initVoiceDraft()
    local badge=CreateFrame("Frame",nil,UIParent)
    badge:SetFrameStrata("TOOLTIP")
    badge:Hide()
    local tiles={}
    for i=1,144 do tiles[i]=badge:CreateTexture(nil,"OVERLAY") end
    local caption=badge:CreateFontString(nil,"OVERLAY","GameFontNormalSmall")
    caption:SetPoint("LEFT",badge,"RIGHT",5,0)
    caption:SetText(TF.t("Voice draft","Bozza vocale"))
    local bindingOwner=CreateFrame("Frame",nil,UIParent)
    local openKey
    local function checkBinding()
        if InCombatLockdown() or not SetOverrideBinding then return end
        if openKey then
            local chord="CTRL-SHIFT-F"..openKey
            if GetBindingAction(chord,true)=="TALKINGFOREVER_DRAFT" and GetBindingAction(chord,false)=="" then return end
            ClearOverrideBindings(bindingOwner)
            openKey=nil
        end
        for n=12,7,-1 do
            local chord="CTRL-SHIFT-F"..n
            if GetBindingAction(chord,true)=="" then
                SetOverrideBinding(bindingOwner,false,chord,"TALKINGFOREVER_DRAFT")
                if GetBindingAction(chord,true)=="TALKINGFOREVER_DRAFT" then openKey=n; return end
            end
        end
    end
    bindingOwner:RegisterEvent("PLAYER_ENTERING_WORLD")
    bindingOwner:RegisterEvent("PLAYER_REGEN_ENABLED")
    bindingOwner:RegisterEvent("UPDATE_BINDINGS")
    bindingOwner:SetScript("OnEvent",function() C_Timer.After(0,checkBinding) end)
    local previous, scale, lastRows
    local function update()
        local id,rev,used,room,flags,dest,signature=TF.draftStatus()
        local canOpen=not id and openKey and TF.db and TF.db.enabled and not InCombatLockdown()
            and not ChatFrameUtil.GetActiveWindow() and GetCurrentKeyBoardFocus and not GetCurrentKeyBoardFocus()
            and GetBindingAction("CTRL-SHIFT-F"..openKey,true)=="TALKINGFOREVER_DRAFT"
        if not id and not canOpen then badge:Hide(); previous=nil; return end
        local width=GetPhysicalScreenSize()
        if not width or width <= 0 then badge:Hide(); return end
        local px=UIParent:GetWidth()/width
        if px ~= scale then
            scale=px
            badge:ClearAllPoints()
            badge:SetPoint("TOPLEFT",UIParent,"TOPLEFT",8*px,-8*px)
            badge:SetSize(24*px,54*px)
            for i,tile in ipairs(tiles) do
                tile:ClearAllPoints()
                tile:SetPoint("TOPLEFT",badge,"TOPLEFT",((i-1)%8)*3*px,-math.floor((i-1)/8)*3*px)
                tile:SetSize(3*px,3*px)
            end
        end
        local values
        if canOpen then
            values={213,58,openKey,255-openKey,147}
        else
            values={165,math.floor(id/65536),math.floor(id/256)%256,id%256,rev,used,room,flags,0,90}
            for i=1,8 do values[9]=(values[9]+i*values[i])%251 end
            values[11],values[12],values[13]=math.floor(dest/65536),math.floor(dest/256)%256,dest%256
            values[14],values[15],values[16]=math.floor(signature/256),signature%256,0
            for i=1,15 do values[16]=(values[16]+i*values[i])%251 end
            values[17]=math.floor(GetTime()*4)%256
            values[18]=(values[16]+values[17])%251
        end
        local state=string.char(unpack(values))
        if previous~=state then
            previous=state
            if lastRows~=#values then
                for i,tile in ipairs(tiles) do tile:SetShown(i<=#values*8) end
                lastRows=#values
            end
            caption:SetShown(id~=nil)
            if id then caption:SetText(flags==8 and TF.t("Dictation paused","Dettatura in pausa") or
                (flags%2==1 and TF.t("Voice draft","Bozza vocale") or TF.t("Review draft","Controlla la bozza"))) end
            for row,v in ipairs(values) do
                for col=0,7 do
                    local c=math.floor(v/2^(7-col))%2
                    tiles[(row-1)*8+col+1]:SetColorTexture(c,c,c,1)
                end
            end
        end
        badge:Show()
    end
    local watcher=CreateFrame("Frame",nil,UIParent)
    local elapsed=1
    watcher:SetScript("OnUpdate",function(_,dt)
        elapsed=elapsed+(dt or 0)
        if current or ChatFrameUtil.GetActiveWindow() or elapsed>=.12 then
            elapsed=0
            update()
        end
    end)
end
